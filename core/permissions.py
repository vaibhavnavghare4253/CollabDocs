from rest_framework import permissions
from workspaces.models import WorkspaceMember


def get_user_workspace_role(user, workspace_id):
    """Return the user's role in the given workspace, or None if not a member."""
    if not user or not user.is_authenticated or not workspace_id:
        return None
    return (
        WorkspaceMember.objects.filter(workspace_id=workspace_id, user=user)
        .values_list('role', flat=True)
        .first()
    )


class IsWorkspaceMember(permissions.BasePermission):
    """Allow access only to members (admin, editor, or viewer) of the workspace."""

    message = 'You must be a member of this workspace to perform this action.'

    def has_object_permission(self, request, view, obj):
        workspace_id = getattr(obj, 'workspace_id', None) or getattr(obj, 'id', None)
        return get_user_workspace_role(request.user, workspace_id) is not None


class IsWorkspaceAdmin(permissions.BasePermission):
    """Allow access only to workspace admins."""

    message = 'Only workspace admins can perform this action.'

    def has_object_permission(self, request, view, obj):
        workspace_id = getattr(obj, 'workspace_id', None) or getattr(obj, 'id', None)
        role = get_user_workspace_role(request.user, workspace_id)
        return role == WorkspaceMember.Role.ADMIN


class WorkspaceDocumentPermission(permissions.BasePermission):
    """
    Role-based access control for Document endpoints:
    - ADMIN: create, read, update, archive documents, manage tags, view versions/stats.
    - EDITOR: create, read, update documents (cannot archive), manage tags, view versions/stats.
    - VIEWER: read-only access to documents, versions, and stats.
    - Non-members: denied access.
    """

    message = 'You do not have permission to perform this action on this document.'

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if view.action == 'create':
            workspace_id = request.data.get('workspace')
            if not workspace_id:
                # Let serializer handle missing workspace field validation (400)
                return True
            role = get_user_workspace_role(request.user, workspace_id)
            if role not in (WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.EDITOR):
                self.message = 'Only workspace admins or editors can create documents.'
                return False
            if request.data.get('status') == 'archived' and role != WorkspaceMember.Role.ADMIN:
                self.message = 'Only workspace admins can create archived documents.'
                return False
        return True

    def has_object_permission(self, request, view, obj):
        role = get_user_workspace_role(request.user, obj.workspace_id)
        if role is None:
            self.message = 'You are not a member of this document\'s workspace.'
            return False

        if request.method in permissions.SAFE_METHODS or view.action in ('versions', 'stats', 'retrieve'):
            return True

        if role == WorkspaceMember.Role.VIEWER:
            self.message = 'Viewers cannot modify documents or manage tags.'
            return False

        if view.action in ('update', 'partial_update'):
            if request.data.get('status') == 'archived' and role != WorkspaceMember.Role.ADMIN:
                self.message = 'Only workspace admins can archive documents.'
                return False

        if view.action == 'destroy' and role != WorkspaceMember.Role.ADMIN:
            self.message = 'Only workspace admins can delete documents.'
            return False

        return role in (WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.EDITOR)


class WorkspaceCommentPermission(permissions.BasePermission):
    """
    Role-based access control for Comment endpoints:
    - ADMIN & EDITOR: view and create comments/replies.
    - VIEWER: view comments only.
    - Non-members: denied access.
    """

    message = 'You do not have permission to perform this action on comments.'

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if view.action == 'create':
            document_id = request.data.get('document')
            if not document_id:
                return True
            from documents.models import Document

            workspace_id = (
                Document.objects.filter(id=document_id)
                .values_list('workspace_id', flat=True)
                .first()
            )
            if not workspace_id:
                return True
            role = get_user_workspace_role(request.user, workspace_id)
            if role not in (WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.EDITOR):
                self.message = 'Only workspace admins or editors can add comments.'
                return False
        return True

    def has_object_permission(self, request, view, obj):
        role = get_user_workspace_role(request.user, obj.document.workspace_id)
        if role is None:
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return role in (WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.EDITOR)
