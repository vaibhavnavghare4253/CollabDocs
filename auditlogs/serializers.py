from rest_framework import serializers
from auditlogs.models import AuditLog
from users.serializers import UserSummarySerializer


class AuditLogSerializer(serializers.ModelSerializer):
    """Serializer for read-only AuditLog entries."""

    actor = UserSummarySerializer(read_only=True)

    class Meta:
        model = AuditLog
        fields = ['id', 'actor', 'action', 'model_name', 'object_id', 'timestamp']
        read_only_fields = fields
