from rest_framework import mixins, viewsets
from rest_framework.permissions import IsAuthenticated
from tags.models import Tag
from tags.serializers import TagSerializer


class TagViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """ViewSet for creating and listing reusable document tags."""

    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    permission_classes = [IsAuthenticated]
