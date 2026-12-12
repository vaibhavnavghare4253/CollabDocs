from unittest.mock import patch
from rest_framework import status
from rest_framework.test import APITestCase
from documents.models import Document, DocumentVersion
from users.models import User
from workspaces.models import Workspace, WorkspaceMember


class TransactionRollbackTests(APITestCase):
    """Verify atomic transaction rollbacks on failure for Workspace and Document operations."""

    def setUp(self):
        self.owner = User.objects.create_user(
            email='txowner@example.com',
            first_name='Tx',
            last_name='Owner',
            phone='2000000001',
            password='password123',
        )
        self.client.force_authenticate(user=self.owner)

    def test_workspace_creation_rolls_back_when_membership_fails(self):
        initial_ws_count = Workspace.objects.count()
        initial_member_count = WorkspaceMember.objects.count()

        with patch(
            'workspaces.views.WorkspaceMember.objects.create',
            side_effect=RuntimeError('Simulated DB failure during membership creation'),
        ):
            with self.assertRaises(RuntimeError):
                self.client.post('/api/workspaces/', {'name': 'Rollback WS'}, format='json')

        self.assertEqual(Workspace.objects.count(), initial_ws_count)
        self.assertEqual(WorkspaceMember.objects.count(), initial_member_count)

    def test_document_creation_rolls_back_when_version_creation_fails(self):
        ws_resp = self.client.post('/api/workspaces/', {'name': 'Doc TX WS'}, format='json')
        ws_id = ws_resp.data['id']
        initial_doc_count = Document.objects.count()
        initial_version_count = DocumentVersion.objects.count()

        with patch(
            'documents.views.DocumentVersion.objects.create',
            side_effect=RuntimeError('Simulated DB failure during version creation'),
        ):
            with self.assertRaises(RuntimeError):
                self.client.post(
                    '/api/documents/',
                    {'title': 'Fail Doc', 'content': 'Body', 'workspace': ws_id},
                    format='json',
                )

        self.assertEqual(Document.objects.count(), initial_doc_count)
        self.assertEqual(DocumentVersion.objects.count(), initial_version_count)

    def test_document_update_rolls_back_when_version_creation_fails(self):
        ws_resp = self.client.post('/api/workspaces/', {'name': 'Update TX WS'}, format='json')
        ws_id = ws_resp.data['id']
        doc_resp = self.client.post(
            '/api/documents/',
            {'title': 'Stable Doc', 'content': 'Original content', 'workspace': ws_id},
            format='json',
        )
        doc_id = doc_resp.data['id']

        with patch(
            'documents.views.DocumentVersion.objects.create',
            side_effect=RuntimeError('Simulated DB failure on update version'),
        ):
            with self.assertRaises(RuntimeError):
                self.client.put(
                    f'/api/documents/{doc_id}/',
                    {'title': 'Stable Doc', 'content': 'Corrupted update', 'workspace': ws_id},
                    format='json',
                )

        doc = Document.objects.get(id=doc_id)
        self.assertEqual(doc.content, 'Original content')
        self.assertEqual(doc.versions.count(), 1)
