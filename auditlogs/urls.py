from rest_framework.routers import DefaultRouter
from auditlogs.views import AuditLogViewSet

router = DefaultRouter()
router.register(r'audit-logs', AuditLogViewSet, basename='auditlog')

urlpatterns = router.urls
