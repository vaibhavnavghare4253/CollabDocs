from rest_framework import serializers
from users.models import User
from users.serializers import UserSummarySerializer
from workspaces.models import Workspace, WorkspaceMember


class WorkspaceSerializer(serializers.ModelSerializer):
    """Serializer for Workspace creation and retrieval."""

    owner = UserSummarySerializer(read_only=True)
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Workspace
        fields = ['id', 'name', 'owner', 'is_active', 'member_count', 'created_at']
        read_only_fields = ['id', 'owner', 'created_at', 'member_count']

    def get_member_count(self, obj):
        # Use annotated count if available to avoid extra query
        if hasattr(obj, 'member_count'):
            return obj.member_count
        return obj.members.count()

    def validate_name(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Workspace name cannot be blank.')
        return cleaned


class WorkspaceMemberSerializer(serializers.ModelSerializer):
    """Serializer for adding and listing workspace members with role validation."""

    user_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        source='user',
        write_only=True,
    )
    user = UserSummarySerializer(read_only=True)

    class Meta:
        model = WorkspaceMember
        fields = ['id', 'workspace', 'user_id', 'user', 'role', 'joined_at']
        read_only_fields = ['id', 'workspace', 'user', 'joined_at']

    def validate_role(self, value):
        if value not in WorkspaceMember.Role.values:
            raise serializers.ValidationError(
                f'Invalid role "{value}". Allowed roles: {", ".join(WorkspaceMember.Role.values)}.'
            )
        return value
