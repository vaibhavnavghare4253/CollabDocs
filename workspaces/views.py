from django.db import IntegrityError, transaction
from django.db.models import Count
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from auditlogs.models import AuditLog
from comments.models import Comment
from core.permissions import IsWorkspaceAdmin, IsWorkspaceMember
from documents.models import Document
from workspaces.models import Workspace, WorkspaceMember
from workspaces.serializers import WorkspaceMemberSerializer, WorkspaceSerializer


class WorkspaceViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """
    ViewSet for Workspace management, member management, and workspace statistics.
    """

    serializer_class = WorkspaceSerializer

    def get_queryset(self):
        # Only return workspaces where the authenticated user is a member;
        # use select_related for owner and annotate for member_count to avoid N+1 queries.
        user_workspace_ids = WorkspaceMember.objects.filter(
            user=self.request.user
        ).values_list('workspace_id', flat=True)
        return (
            Workspace.objects.filter(id__in=user_workspace_ids)
            .select_related('owner')
            .annotate(member_count=Count('members', distinct=True))
        )

    def get_permissions(self):
        if self.action in ('retrieve', 'summary'):
            return [IsAuthenticated(), IsWorkspaceMember()]
        if self.action == 'members':
            if self.request.method == 'POST':
                return [IsAuthenticated(), IsWorkspaceAdmin()]
            return [IsAuthenticated(), IsWorkspaceMember()]
        return [IsAuthenticated()]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Atomic creation: workspace + owner admin membership + audit log
        with transaction.atomic():
            workspace = serializer.save(owner=request.user)
            WorkspaceMember.objects.create(
                workspace=workspace,
                user=request.user,
                role=WorkspaceMember.Role.ADMIN,
            )
            AuditLog.objects.create(
                actor=request.user,
                action='created',
                model_name='Workspace',
                object_id=str(workspace.id),
            )

        output = self.get_serializer(
            self.get_queryset().get(id=workspace.id)
        )
        return Response(output.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get', 'post'], url_path='members')
    def members(self, request, pk=None):
        """
        GET /api/workspaces/{id}/members/ - List all workspace members.
        POST /api/workspaces/{id}/members/ - Add a member to the workspace (Admin only).
        """
        workspace = self.get_object()

        if request.method == 'GET':
            members_qs = (
                WorkspaceMember.objects.filter(workspace=workspace)
                .select_related('user')
                .order_by('joined_at')
            )
            page = self.paginate_queryset(members_qs)
            if page is not None:
                serializer = WorkspaceMemberSerializer(page, many=True)
                return self.get_paginated_response(serializer.data)
            serializer = WorkspaceMemberSerializer(members_qs, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

        serializer = WorkspaceMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                member = WorkspaceMember.objects.create(
                    workspace=workspace,
                    user=serializer.validated_data['user'],
                    role=serializer.validated_data['role'],
                )
                AuditLog.objects.create(
                    actor=request.user,
                    action='added_member',
                    model_name='WorkspaceMember',
                    object_id=str(member.id),
                )
        except IntegrityError:
            return Response(
                {
                    'error': 'Conflict',
                    'detail': 'This user is already a member of the workspace.',
                },
                status=status.HTTP_409_CONFLICT,
            )

        output = WorkspaceMemberSerializer(member)
        return Response(output.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get'], url_path='summary')
    def summary(self, request, pk=None):
        """
        GET /api/workspaces/{id}/summary/ - Aggregate workspace statistics.
        """
        workspace = self.get_object()

        doc_stats = Document.objects.filter(workspace=workspace).aggregate(
            total_documents=Count('id', distinct=True),
        )
        member_stats = WorkspaceMember.objects.filter(workspace=workspace).aggregate(
            total_members=Count('id', distinct=True),
        )
        comment_stats = Comment.objects.filter(document__workspace=workspace).aggregate(
            total_comments=Count('id', distinct=True),
        )
        status_counts_qs = (
            Document.objects.filter(workspace=workspace)
            .values('status')
            .annotate(count=Count('id'))
        )
        documents_by_status = {item['status']: item['count'] for item in status_counts_qs}

        return Response(
            {
                'workspace_id': str(workspace.id),
                'workspace_name': workspace.name,
                'total_documents': doc_stats['total_documents'],
                'total_members': member_stats['total_members'],
                'total_comments': comment_stats['total_comments'],
                'documents_by_status': documents_by_status,
            },
            status=status.HTTP_200_OK,
        )
