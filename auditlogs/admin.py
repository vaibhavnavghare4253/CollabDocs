from django.contrib import admin
from auditlogs.models import AuditLog

admin.site.register(AuditLog)
