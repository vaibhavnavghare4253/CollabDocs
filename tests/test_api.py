import io
from contextlib import redirect_stdout
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from auditlogs.models import AuditLog
from comments.models import Comment
from documents.models import Document, DocumentVersion
from tags.models import Tag
from users.models import User
from workspaces.models import Workspace, WorkspaceMember


class CollabDocsAPITests(APITestCase):
    """Comprehensive API tests covering all 17 endpoints, signals, middleware, and query optimization."""

    def setUp(self):
        self.owner = User.objects.create_user(
            email='owner@example.com',
            first_name='Alice',
            last_name='Owner',
            phone='1000000001',
            password='password123',
        )
        self.collaborator = User.objects.create_user(
            email='collab@example.com',
            first_name='Bob',
            last_name='Editor',
            phone='1000000002',
            password='password123',
        )

    def test_user_registration_retrieval_and_validation(self):
        # Create user
        response = self.client.post(
            '/api/users/',
            {
                'first_name': 'Charlie',
                'last_name': 'User',
                'email': 'charlie@example.com',
                'phone': '1000000003',
                'password': 'secret123',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('token', response.data)
        user_id = response.data['id']

        # Reject duplicate email
        dup_email = self.client.post(
            '/api/users/',
            {
                'first_name': 'Charlie',
                'last_name': 'Dup',
                'email': 'charlie@example.com',
                'phone': '1000000004',
            },
            format='json',
        )
        self.assertEqual(dup_email.status_code, status.HTTP_400_BAD_REQUEST)

        # Reject invalid email
        invalid_resp = self.client.post(
            '/api/users/',
            {
                'first_name': 'Bad',
                'last_name': 'Data',
                'email': 'not-an-email',
                'phone': '1000000005',
            },
            format='json',
        )
        self.assertEqual(invalid_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Retrieve user
        self.client.force_authenticate(user=self.owner)
        get_resp = self.client.get(f'/api/users/{user_id}/')
        self.assertEqual(get_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(get_resp.data['email'], 'charlie@example.com')

    def test_workspace_lifecycle_members_duplicate_409_and_summary(self):
        self.client.force_authenticate(user=self.owner)

        # Create workspace
        ws_resp = self.client.post(
            '/api/workspaces/',
            {'name': 'Engineering Docs'},
            format='json',
        )
        self.assertEqual(ws_resp.status_code, status.HTTP_201_CREATED)
        ws_id = ws_resp.data['id']

        # Verify owner automatically became admin
        self.assertTrue(
            WorkspaceMember.objects.filter(
                workspace_id=ws_id,
                user=self.owner,
                role=WorkspaceMember.Role.ADMIN,
            ).exists()
        )

        # Retrieve workspace
        detail_resp = self.client.get(f'/api/workspaces/{ws_id}/')
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_resp.data['member_count'], 1)

        # Add member
        add_resp = self.client.post(
            f'/api/workspaces/{ws_id}/members/',
            {'user_id': str(self.collaborator.id), 'role': 'editor'},
            format='json',
        )
        self.assertEqual(add_resp.status_code, status.HTTP_201_CREATED)

        # Reject duplicate member with 409 Conflict
        dup_resp = self.client.post(
            f'/api/workspaces/{ws_id}/members/',
            {'user_id': str(self.collaborator.id), 'role': 'viewer'},
            format='json',
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_409_CONFLICT)

        # Retrieve workspace members
        members_resp = self.client.get(f'/api/workspaces/{ws_id}/members/')
        self.assertEqual(members_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(members_resp.data['count'], 2)

        # Create documents & comments for summary check
        doc = Document.objects.create(
            title='API Spec',
            content='Initial spec',
            workspace_id=ws_id,
            created_by=self.owner,
            status=Document.Status.PUBLISHED,
        )
        Comment.objects.create(document=doc, author=self.owner, content='Looks good')

        summary_resp = self.client.get(f'/api/workspaces/{ws_id}/summary/')
        self.assertEqual(summary_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(summary_resp.data['total_documents'], 1)
        self.assertEqual(summary_resp.data['total_members'], 2)
        self.assertEqual(summary_resp.data['total_comments'], 1)
        self.assertEqual(summary_resp.data['documents_by_status']['published'], 1)

    def test_document_versioning_filtering_stats_and_tags(self):
        self.client.force_authenticate(user=self.owner)
        ws_resp = self.client.post('/api/workspaces/', {'name': 'Product'}, format='json')
        ws_id = ws_resp.data['id']

        # Create document -> v1
        doc_resp = self.client.post(
            '/api/documents/',
            {
                'title': 'Roadmap 2026',
                'content': 'Version 1 content',
                'workspace': ws_id,
                'status': 'draft',
            },
            format='json',
        )
        self.assertEqual(doc_resp.status_code, status.HTTP_201_CREATED)
        doc_id = doc_resp.data['id']
        self.assertEqual(DocumentVersion.objects.filter(document_id=doc_id).count(), 1)
        self.assertEqual(doc_resp.data['latest_version'], 1)

        # Update document -> v2
        upd_resp = self.client.put(
            f'/api/documents/{doc_id}/',
            {
                'title': 'Roadmap 2026',
                'content': 'Version 2 content',
                'workspace': ws_id,
                'status': 'published',
            },
            format='json',
        )
        self.assertEqual(upd_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(DocumentVersion.objects.filter(document_id=doc_id).count(), 2)
        self.assertEqual(upd_resp.data['latest_version'], 2)

        # Retrieve versions
        ver_resp = self.client.get(f'/api/documents/{doc_id}/versions/')
        self.assertEqual(ver_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(ver_resp.data['count'], 2)
        self.assertEqual(ver_resp.data['results'][0]['version_number'], 2)

        # Create tag & reject duplicate
        tag_resp = self.client.post('/api/tags/', {'name': 'backend'}, format='json')
        self.assertEqual(tag_resp.status_code, status.HTTP_201_CREATED)
        tag_id = tag_resp.data['id']

        dup_tag = self.client.post('/api/tags/', {'name': 'Backend'}, format='json')
        self.assertEqual(dup_tag.status_code, status.HTTP_400_BAD_REQUEST)

        # Assign tag to document (and verify idempotent assignment)
        assign_resp = self.client.post(
            f'/api/documents/{doc_id}/tags/',
            {'tag_ids': [tag_id]},
            format='json',
        )
        self.assertEqual(assign_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(assign_resp.data['tags']), 1)

        # Filter documents with Q search, status__in, and tag
        list_resp = self.client.get(
            f'/api/documents/?workspace={ws_id}&status=draft,published&tag=backend&search=Version 2'
        )
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data['count'], 1)

        # Document stats
        stats_resp = self.client.get(f'/api/documents/{doc_id}/stats/')
        self.assertEqual(stats_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(stats_resp.data['total_versions'], 2)
        self.assertEqual(stats_resp.data['total_contributors'], 1)
        self.assertEqual(stats_resp.data['total_tags'], 1)

    def test_comments_threading_and_cross_document_rejection(self):
        self.client.force_authenticate(user=self.owner)
        ws = Workspace.objects.create(name='Comments WS', owner=self.owner)
        WorkspaceMember.objects.create(
            workspace=ws, user=self.owner, role=WorkspaceMember.Role.ADMIN
        )
        doc1 = Document.objects.create(
            title='Doc 1', content='C1', workspace=ws, created_by=self.owner
        )
        doc2 = Document.objects.create(
            title='Doc 2', content='C2', workspace=ws, created_by=self.owner
        )

        # Top-level comment
        c1 = self.client.post(
            '/api/comments/',
            {'document': str(doc1.id), 'content': 'Top comment'},
            format='json',
        )
        self.assertEqual(c1.status_code, status.HTTP_201_CREATED)
        parent_id = c1.data['id']

        # Reply on same document
        reply = self.client.post(
            '/api/comments/',
            {'document': str(doc1.id), 'content': 'Reply', 'parent': parent_id},
            format='json',
        )
        self.assertEqual(reply.status_code, status.HTTP_201_CREATED)

        # Reject parent from another document
        bad_reply = self.client.post(
            '/api/comments/',
            {'document': str(doc2.id), 'content': 'Bad reply', 'parent': parent_id},
            format='json',
        )
        self.assertEqual(bad_reply.status_code, status.HTTP_400_BAD_REQUEST)

        # Retrieve threaded comments and verify bounded query count (N+1 avoided)
        with self.assertNumQueries(4):
            # 1: count, 2: comments+author+doc+parent, 3: replies+author, 4: workspace_ids
            # (or fewer depending on pagination)
            list_resp = self.client.get(f'/api/comments/?document={doc1.id}')
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data['count'], 1)
        self.assertEqual(len(list_resp.data['results'][0]['replies']), 1)

    def test_audit_logs_signal_and_middleware_logging(self):
        self.client.force_authenticate(user=self.owner)
        ws_resp = self.client.post('/api/workspaces/', {'name': 'Audit WS'}, format='json')
        ws_id = ws_resp.data['id']

        buf = io.StringIO()
        with redirect_stdout(buf):
            doc_resp = self.client.post(
                '/api/documents/',
                {'title': 'Audited Doc', 'content': 'Hello', 'workspace': ws_id},
                format='json',
            )
        log_output = buf.getvalue()
        self.assertIn('[REQUEST] POST /api/documents/ | STATUS: 201 | TIME:', log_output)
        self.assertIn('ms', log_output)

        doc_id = doc_resp.data['id']
        self.assertTrue(
            AuditLog.objects.filter(
                model_name='Document', object_id=doc_id, action='created', actor=self.owner
            ).exists()
        )

        # Update document and verify 'updated' audit log from signal
        self.client.put(
            f'/api/documents/{doc_id}/',
            {'title': 'Audited Doc', 'content': 'Updated', 'workspace': ws_id},
            format='json',
        )
        self.assertTrue(
            AuditLog.objects.filter(
                model_name='Document', object_id=doc_id, action='updated'
            ).exists()
        )

        # Filter audit logs by actor
        audit_resp = self.client.get(f'/api/audit-logs/?actor={self.owner.id}')
        self.assertEqual(audit_resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(audit_resp.data['count'], 3)
