from django.contrib import admin
from documents.models import Document, DocumentVersion

admin.site.register(Document)
admin.site.register(DocumentVersion)
