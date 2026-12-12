from rest_framework import serializers
from comments.models import Comment
from users.serializers import UserSummarySerializer


class CommentReplySerializer(serializers.ModelSerializer):
    """Serializer for nested replies on a comment."""

    author = UserSummarySerializer(read_only=True)

    class Meta:
        model = Comment
        fields = ['id', 'document', 'author', 'content', 'parent', 'created_at']
        read_only_fields = fields


class CommentSerializer(serializers.ModelSerializer):
    """Serializer for top-level comments and threaded replies with cross-document validation."""

    author = UserSummarySerializer(read_only=True)
    replies = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = ['id', 'document', 'author', 'content', 'parent', 'replies', 'created_at']
        read_only_fields = ['id', 'author', 'replies', 'created_at']

    def get_replies(self, obj):
        # Relies on prefetch_related('replies__author') in the view to avoid N+1 queries
        replies_qs = obj.replies.all()
        return CommentReplySerializer(replies_qs, many=True).data

    def validate_content(self, value):
        if not value.strip():
            raise serializers.ValidationError('Comment content cannot be blank.')
        return value

    def validate(self, attrs):
        parent = attrs.get('parent')
        document = attrs.get('document')
        if parent and document and parent.document_id != document.id:
            raise serializers.ValidationError(
                {'parent': 'Parent comment must belong to the same document.'}
            )
        return attrs
