from rest_framework import mixins, status, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from users.models import User
from users.serializers import UserSerializer


class UserViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """
    ViewSet for User registration (POST /api/users/) and retrieval (GET /api/users/{id}/).
    """

    queryset = User.objects.all()
    serializer_class = UserSerializer

    def get_permissions(self):
        if self.action == 'create':
            return [AllowAny()]
        return [IsAuthenticated()]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={'include_token': True})
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        output_serializer = self.get_serializer(user, context={'include_token': True})
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)
