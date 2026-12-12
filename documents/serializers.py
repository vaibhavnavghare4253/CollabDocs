from rest_framework import serializers
from documents.models import Document, DocumentVersion
from tags.models import Tag
from users.serializers import UserSummarySerializer


class TagBriefSerializer(serializers.ModelSerializer):
    """Minimal tag representation nested inside Document responses."""

    class Meta:
        model = Tag
        fields = ['id', 'name']
        read_only_fields = fields


class DocumentVersionSerializer(serializers.ModelSerializer):
    """Serializer for immutable DocumentVersion snapshots."""

    saved_by = UserSummarySerializer(read_only=True)

    class Meta:
        model = DocumentVersion
        fields = ['id', 'document', 'content', 'version_number', 'saved_by', 'saved_at']
        read_only_fields = fields


class DocumentSerializer(serializers.ModelSerializer):
    """Serializer for Document CRUD with custom status validation and latest version info."""

    created_by = UserSummarySerializer(read_only=True)
    tags = TagBriefSerializer(many=True, read_only=True)
    latest_version = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            'id',
            'title',
            'content',
            'workspace',
            'created_by',
            'status',
            'tags',
            'latest_version',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_by', 'tags', 'latest_version', 'created_at', 'updated_at']

    def get_latest_version(self, obj):
        if hasattr(obj, 'latest_version_number') and obj.latest_version_number is not None:
            return obj.latest_version_number
        latest = obj.versions.first()
        return latest.version_number if latest else 0

    def validate_title(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Document title cannot be blank.')
        return cleaned

    def validate_status(self, value):
        if value not in Document.Status.values:
            raise serializers.ValidationError(
                f'Invalid status "{value}". Allowed statuses: {", ".join(Document.Status.values)}.'
            )
        return value

    def validate(self, attrs):
        # Prevent moving a document to a different workspace on update
        if self.instance and 'workspace' in attrs and attrs['workspace'] != self.instance.workspace:
            raise serializers.ValidationError(
                {'workspace': 'Cannot move an existing document to another workspace.'}
            )
        return attrs


class DocumentTagAssignSerializer(serializers.Serializer):
    """Serializer for assigning one or more existing tags to a document."""

    tag_ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
        help_text='List of existing Tag UUIDs to associate with the document.',
    )

    def validate_tag_ids(self, value):
        unique_ids = list(dict.fromkeys(value))
        existing_tags = list(Tag.objects.filter(id__in=unique_ids))
        if len(existing_tags) != len(unique_ids):
            found_ids = {tag.id for tag in existing_tags}
            missing = [str(uid) for uid in unique_ids if uid not in found_ids]
            raise serializers.ValidationError(
                f'One or more tags do not exist: {", ".join(missing)}'
            )
        self._validated_tags = existing_tags
        return unique_ids
