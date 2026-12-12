# CollabDocs – Collaborative Document Management API

A production-quality REST API built with **Django 5.2**, **Django REST Framework**, and **PostgreSQL**, providing collaborative workspaces, role-based access control, atomic document versioning, threaded comments, tagging, request logging middleware, and signal-driven audit trails.

---

## 1. Features

- **UUID Primary Keys** across all 8 database models.
- **Custom User Model** (`users.User`) with email-based authentication and DRF Token / Basic / Session auth.
- **Atomic Workspace Creation**: creates the workspace, assigns the owner as `admin`, and records an `AuditLog` in a single `transaction.atomic()` block.
- **Atomic Document Versioning**: every `POST /api/documents/` and `PUT /api/documents/{id}/` saves the document and creates an immutable `DocumentVersion` (`document.versions.count() + 1`) inside `transaction.atomic()`.
- **Role-Based Access Control (RBAC)**: `admin`, `editor`, and `viewer` permissions enforced at workspace and document levels.
- **Threaded Comments**: supports top-level comments and nested replies with cross-document parent validation.
- **Tagging**: reusable tags with duplicate prevention via `ManyToManyField`.
- **Signal-Driven Audit Logging**: `Document` `post_save` signal logs `created` and `updated` events to `AuditLog`.
- **Request Logging Middleware**: prints HTTP method, path, status code, and execution time in milliseconds for every request.
- **Query Optimization**: `select_related()`, `prefetch_related()`, `annotate()`, `aggregate()`, `values_list()`, `Q` objects, and pagination.

---

## 2. Technology Stack

- **Python**: 3.13 (compatible with 3.12+)
- **Django**: 5.2.20
- **Django REST Framework**: 3.18.3
- **PostgreSQL**: 16+ / 17 (`psycopg[binary]` 3.3.10)
- **django-filter**: 26.2
- **python-dotenv**: 1.2.4

---

## 3. Project Architecture

```text
CollabDocs/
├── config/             # Project settings, root URLs, WSGI/ASGI
├── core/               # Middleware, RBAC permissions, pagination, exception handler
├── users/              # Custom UUID User model, registration & retrieval
├── workspaces/         # Workspace, WorkspaceMember, summary aggregations
├── documents/          # Document, DocumentVersion, post_save signals, filtering, stats
├── comments/           # Threaded Comment model & N+1-free nested serialization
├── tags/               # Tag model & M2M assignment
├── auditlogs/          # AuditLog model & actor/date-range filtering
├── tests/              # Automated API, transaction rollback, and RBAC tests
├── postman_collection.json
├── requirements.txt
├── .env.example
└── manage.py
```

---

## 4. Database Models

| Model | Key Fields | Constraints / Notes |
| --- | --- | --- |
| `User` | `id` (UUID), `first_name`, `last_name`, `email` (unique), `phone` (unique), `created_at` | `AUTH_USER_MODEL`, email login |
| `Workspace` | `id` (UUID), `name`, `owner` (FK), `is_active`, `created_at` | Owner added as `admin` atomically |
| `WorkspaceMember` | `id` (UUID), `workspace` (FK), `user` (FK), `role`, `joined_at` | `UniqueConstraint(['workspace', 'user'])` -> HTTP 409 |
| `Document` | `id` (UUID), `title`, `content`, `workspace` (FK), `created_by` (FK), `status`, `updated_at` | Statuses: `draft`, `published`, `archived` |
| `DocumentVersion` | `id` (UUID), `document` (FK, `related_name='versions'`), `content`, `version_number`, `saved_by`, `saved_at` | Per-document `versions.count() + 1` |
| `Comment` | `id` (UUID), `document` (FK), `author` (FK), `content`, `parent` (self FK), `created_at` | Parent must belong to same document |
| `Tag` | `id` (UUID), `name` (unique), `documents` (M2M, `related_name='tags'`) | Auto M2M join table |
| `AuditLog` | `id` (UUID), `actor` (FK), `action`, `model_name`, `object_id`, `timestamp` | Written by signals & workspace actions |

---

## 5. Role-Based Access Control (RBAC)

- **Admin**: Manage workspace, add members, assign roles, create/edit/archive documents, manage tags, add comments, view versions/stats.
- **Editor**: View workspace, create/edit documents (cannot archive), manage tags, add comments, view versions/stats.
- **Viewer**: Read-only access to workspace, documents, versions, stats, and comments.
- **Non-members**: Denied access to workspace resources; identity spoofing is prevented by deriving `owner`, `created_by`, `saved_by`, `author`, and `actor` strictly from `request.user`.

---

## 6. All 17 Mandatory API Endpoints

| # | Method | Endpoint | Description |
| --- | --- | --- | --- |
| 1 | `POST` | `/api/users/` | Register a user (returns `token` for auth) |
| 2 | `GET` | `/api/users/{id}/` | Retrieve user by UUID |
| 3 | `POST` | `/api/workspaces/` | Create workspace + owner admin membership |
| 4 | `GET` | `/api/workspaces/{id}/` | Retrieve workspace details |
| 5 | `POST` | `/api/workspaces/{id}/members/` | Add member with role (409 on duplicate) |
| 6 | `GET` | `/api/workspaces/{id}/members/` | List workspace members |
| 7 | `GET` | `/api/workspaces/{id}/summary/` | Workspace stats (documents, members, comments, status breakdown) |
| 8 | `POST` | `/api/documents/` | Create document + version 1 atomically |
| 9 | `PUT` | `/api/documents/{id}/` | Update document + new version atomically |
| 10 | `GET` | `/api/documents/` | List/filter documents (`workspace`, `status`, `tag`, `title`, `search`, `created_by`, `from`, `to`) |
| 11 | `GET` | `/api/documents/{id}/versions/` | List all versions of a document |
| 12 | `GET` | `/api/documents/{id}/stats/` | Document stats (versions, comments, contributors, tags, last_updated) |
| 13 | `POST` | `/api/documents/{id}/tags/` | Assign tags to document |
| 14 | `POST` | `/api/comments/` | Create top-level comment or threaded reply |
| 15 | `GET` | `/api/comments/?document={id}` | List threaded comments for a document |
| 16 | `POST` | `/api/tags/` | Create a tag |
| 17 | `GET` | `/api/audit-logs/?actor={id}&from={date}&to={date}` | Filter audit logs |

---

## 7. Setup & Installation

### 1. Create and Activate Virtual Environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. PostgreSQL Database Setup
```sql
CREATE DATABASE collabdocs_db;
```

### 3. Environment Variables
Copy `.env.example` to `.env` and fill in your PostgreSQL credentials:
```powershell
Copy-Item .env.example .env
```

### 4. Apply Migrations & Start Server
```powershell
python manage.py migrate
python manage.py runserver
```

### 5. Run Automated Tests
```powershell
python manage.py test
```

### 6. Postman Collection
Import `postman_collection.json` into Postman. Run **1. Create User** first—collection scripts automatically save `user_id`, `auth_token`, `workspace_id`, `document_id`, `comment_id`, and `tag_id` for subsequent requests.

---

## 8. Demo Video Guide (5–10 Minutes)

1. **Middleware Logs**: Start `python manage.py runserver` and hit endpoints in Postman to show `[REQUEST] POST /api/documents/ | STATUS: 201 | TIME: ... ms` in the terminal.
2. **AuditLog Signal**: Update a document via `PUT /api/documents/{id}/`, then query `GET /api/audit-logs/` to show the `updated` entry created by `documents/signals.py`.
3. **Aggregation Endpoint**: Call `GET /api/workspaces/{id}/summary/` and `GET /api/documents/{id}/stats/`.
4. **Atomic Rollback**: Run `python manage.py test tests.test_transactions` to demonstrate automatic rollback when version or membership creation fails mid-transaction.
