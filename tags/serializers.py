from rest_framework import serializers
from tags.models import Tag


class TagSerializer(serializers.ModelSerializer):
    """Serializer for Tag creation and listing with duplicate name validation."""

    class Meta:
        model = Tag
        fields = ['id', 'name']
        read_only_fields = ['id']

    def validate_name(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Tag name cannot be blank.')
        if Tag.objects.filter(name__iexact=cleaned).exists():
            raise serializers.ValidationError(f'Tag "{cleaned}" already exists.')
        return cleaned
