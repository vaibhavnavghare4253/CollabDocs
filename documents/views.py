import uuid
from django.db import transaction
from django.db.models import Count, Max, Q
from django.utils.dateparse import parse_date, parse_datetime
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from core.permissions import WorkspaceDocumentPermission
from documents.models import Document, DocumentVersion
from documents.serializers import (
    DocumentSerializer,
    DocumentTagAssignSerializer,
    DocumentVersionSerializer,
    TagBriefSerializer,
)
from workspaces.models import WorkspaceMember


class DocumentViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """
    ViewSet for collaborative Document CRUD, atomic versioning, filtering,
    version history, statistics, and tag assignment.
    """

    serializer_class = DocumentSerializer
    permission_classes = [IsAuthenticated, WorkspaceDocumentPermission]

    def get_queryset(self):
        # Use values_list() to fetch only workspace UUIDs the user belongs to
        user_workspace_ids = WorkspaceMember.objects.filter(
            user=self.request.user
        ).values_list('workspace_id', flat=True)

        # select_related for FK joins, prefetch_related for M2M/reverse FKs,
        # and annotate for latest_version_number to prevent N+1 queries.
        qs = (
            Document.objects.filter(workspace_id__in=user_workspace_ids)
            .select_related('workspace', 'created_by')
            .prefetch_related('tags', 'versions')
            .annotate(latest_version_number=Max('versions__version_number'))
        )

        if self.action == 'list':
            qs = self._apply_list_filters(qs, self.request.query_params)
        return qs

    def _apply_list_filters(self, queryset, params):
        workspace = params.get('workspace')
        if workspace:
            queryset = queryset.filter(workspace_id=workspace)

        status_param = params.get('status')
        if status_param:
            statuses = [s.strip() for s in status_param.split(',') if s.strip()]
            queryset = queryset.filter(status__in=statuses)

        tag_param = params.get('tag')
        if tag_param:
            try:
                uuid.UUID(tag_param)
                queryset = queryset.filter(tags__id=tag_param)
            except ValueError:
                queryset = queryset.filter(tags__name__iexact=tag_param)

        title = params.get('title')
        if title:
            queryset = queryset.filter(title__icontains=title)

        search = params.get('search') or params.get('q')
        if search:
            # Use Q objects for OR filtering across title and content
            queryset = queryset.filter(
                Q(title__icontains=search) | Q(content__icontains=search)
            )

        created_by = params.get('created_by')
        if created_by:
            queryset = queryset.filter(created_by_id=created_by)

        date_from = params.get('from')
        if date_from:
            dt = parse_datetime(date_from) or parse_date(date_from)
            if dt:
                queryset = queryset.filter(updated_at__gte=dt)

        date_to = params.get('to')
        if date_to:
            dt = parse_datetime(date_to)
            if dt:
                queryset = queryset.filter(updated_at__lte=dt)
            else:
                d = parse_date(date_to)
                if d:
                    queryset = queryset.filter(updated_at__date__lte=d)

        return queryset.distinct()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Atomic document + initial version creation (post_save signal logs AuditLog)
        with transaction.atomic():
            document = serializer.save(created_by=request.user)
            DocumentVersion.objects.create(
                document=document,
                content=document.content,
                version_number=document.versions.count() + 1,
                saved_by=request.user,
            )

        output = self.get_serializer(self.get_queryset().get(id=document.id))
        return Response(output.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)

        # Atomic document update + new version creation (post_save signal logs AuditLog)
        with transaction.atomic():
            instance._updated_by = request.user
            document = serializer.save()
            DocumentVersion.objects.create(
                document=document,
                content=document.content,
                version_number=document.versions.count() + 1,
                saved_by=request.user,
            )

        output = self.get_serializer(self.get_queryset().get(id=document.id))
        return Response(output.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get'], url_path='versions')
    def versions(self, request, pk=None):
        """
        GET /api/documents/{id}/versions/ - Return all versions in descending version order.
        """
        document = self.get_object()
        versions_qs = (
            DocumentVersion.objects.filter(document=document)
            .select_related('saved_by')
            .order_by('-version_number')
        )
        page = self.paginate_queryset(versions_qs)
        if page is not None:
            serializer = DocumentVersionSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = DocumentVersionSerializer(versions_qs, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get'], url_path='stats')
    def stats(self, request, pk=None):
        """
        GET /api/documents/{id}/stats/ - Aggregate version, comment, contributor, and tag stats.
        """
        document = self.get_object()
        version_agg = document.versions.aggregate(
            total_versions=Count('id'),
            total_contributors=Count('saved_by', distinct=True),
        )
        comment_agg = document.comments.aggregate(total_comments=Count('id'))
        tag_agg = document.tags.aggregate(total_tags=Count('id'))

        return Response(
            {
                'document_id': str(document.id),
                'title': document.title,
                'total_versions': version_agg['total_versions'],
                'total_comments': comment_agg['total_comments'],
                'total_contributors': version_agg['total_contributors'],
                'total_tags': tag_agg['total_tags'],
                'last_updated': document.updated_at,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], url_path='tags')
    def tags(self, request, pk=None):
        """
        POST /api/documents/{id}/tags/ - Assign one or more existing tags to a document.
        """
        document = self.get_object()
        serializer = DocumentTagAssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # ManyToManyField.add() ignores existing associations, preventing duplicates
        document.tags.add(*serializer._validated_tags)
        assigned = TagBriefSerializer(document.tags.all(), many=True).data
        return Response(
            {
                'document_id': str(document.id),
                'tags': assigned,
            },
            status=status.HTTP_200_OK,
        )
