from django.contrib import admin
from workspaces.models import Workspace, WorkspaceMember

admin.site.register(Workspace)
admin.site.register(WorkspaceMember)
