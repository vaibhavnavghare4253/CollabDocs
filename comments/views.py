from rest_framework import mixins, viewsets
from rest_framework.permissions import IsAuthenticated
from comments.models import Comment
from comments.serializers import CommentSerializer
from core.permissions import WorkspaceCommentPermission
from workspaces.models import WorkspaceMember


class CommentViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """
    ViewSet for creating comments/threaded replies and listing document comments.
    """

    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticated, WorkspaceCommentPermission]

    def get_queryset(self):
        user_workspace_ids = WorkspaceMember.objects.filter(
            user=self.request.user
        ).values_list('workspace_id', flat=True)

        # select_related for author/document/parent, prefetch_related for nested replies
        # and reply authors to prevent N+1 queries.
        qs = (
            Comment.objects.filter(document__workspace_id__in=user_workspace_ids)
            .select_related('author', 'document', 'parent')
            .prefetch_related('replies__author')
        )

        if self.action == 'list':
            document_id = self.request.query_params.get('document')
            if document_id:
                qs = qs.filter(document_id=document_id, parent__isnull=True)
            else:
                qs = qs.filter(parent__isnull=True)

        return qs

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)
