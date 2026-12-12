from rest_framework import status
from rest_framework.test import APITestCase
from documents.models import Document
from tags.models import Tag
from users.models import User
from workspaces.models import Workspace, WorkspaceMember


class RoleBasedPermissionTests(APITestCase):
    """Verify Admin, Editor, Viewer, and non-member RBAC permissions."""

    def setUp(self):
        self.admin = User.objects.create_user(
            email='admin@example.com',
            first_name='Admin',
            last_name='User',
            phone='3000000001',
            password='password123',
        )
        self.editor = User.objects.create_user(
            email='editor@example.com',
            first_name='Editor',
            last_name='User',
            phone='3000000002',
            password='password123',
        )
        self.viewer = User.objects.create_user(
            email='viewer@example.com',
            first_name='Viewer',
            last_name='User',
            phone='3000000003',
            password='password123',
        )
        self.outsider = User.objects.create_user(
            email='outsider@example.com',
            first_name='Outsider',
            last_name='User',
            phone='3000000004',
            password='password123',
        )

        self.workspace = Workspace.objects.create(name='RBAC Workspace', owner=self.admin)
        WorkspaceMember.objects.create(
            workspace=self.workspace, user=self.admin, role=WorkspaceMember.Role.ADMIN
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace, user=self.editor, role=WorkspaceMember.Role.EDITOR
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace, user=self.viewer, role=WorkspaceMember.Role.VIEWER
        )
        self.document = Document.objects.create(
            title='Shared Doc',
            content='Initial',
            workspace=self.workspace,
            created_by=self.admin,
        )
        self.tag = Tag.objects.create(name='rbac-tag')

    def test_viewer_is_read_only(self):
        self.client.force_authenticate(user=self.viewer)

        # Viewer can read workspace, document, versions, and comments
        self.assertEqual(
            self.client.get(f'/api/workspaces/{self.workspace.id}/').status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(f'/api/documents/{self.document.id}/versions/').status_code,
            status.HTTP_200_OK,
        )

        # Viewer cannot create or update documents, add members, assign tags, or comment
        self.assertEqual(
            self.client.post(
                '/api/documents/',
                {'title': 'Nope', 'content': 'X', 'workspace': str(self.workspace.id)},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.put(
                f'/api/documents/{self.document.id}/',
                {'title': 'Nope', 'content': 'X', 'workspace': str(self.workspace.id)},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                f'/api/documents/{self.document.id}/tags/',
                {'tag_ids': [str(self.tag.id)]},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                '/api/comments/',
                {'document': str(self.document.id), 'content': 'Viewer comment'},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_editor_permissions_and_archive_restriction(self):
        self.client.force_authenticate(user=self.editor)

        # Editor can edit document and add comments, but cannot add members or archive
        self.assertEqual(
            self.client.put(
                f'/api/documents/{self.document.id}/',
                {
                    'title': 'Shared Doc',
                    'content': 'Edited by editor',
                    'workspace': str(self.workspace.id),
                    'status': 'published',
                },
                format='json',
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post(
                '/api/comments/',
                {'document': str(self.document.id), 'content': 'Editor comment'},
                format='json',
            ).status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            self.client.put(
                f'/api/documents/{self.document.id}/',
                {
                    'title': 'Shared Doc',
                    'content': 'Try archive',
                    'workspace': str(self.workspace.id),
                    'status': 'archived',
                },
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                f'/api/workspaces/{self.workspace.id}/members/',
                {'user_id': str(self.outsider.id), 'role': 'viewer'},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_outsider_cannot_access_workspace_resources(self):
        self.client.force_authenticate(user=self.outsider)

        self.assertEqual(
            self.client.get(f'/api/workspaces/{self.workspace.id}/').status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(f'/api/documents/{self.document.id}/').status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.post(
                '/api/documents/',
                {'title': 'Hack', 'content': 'X', 'workspace': str(self.workspace.id)},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
