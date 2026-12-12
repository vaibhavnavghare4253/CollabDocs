from rest_framework import serializers
from rest_framework.authtoken.models import Token
from users.models import User


class UserSummarySerializer(serializers.ModelSerializer):
    """Lightweight user representation for nested responses."""

    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'first_name', 'last_name', 'full_name', 'email']
        read_only_fields = fields

    def get_full_name(self, obj):
        return f'{obj.first_name} {obj.last_name}'.strip()


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User registration and retrieval with custom uniqueness validation."""

    password = serializers.CharField(write_only=True, required=False, min_length=6)
    full_name = serializers.SerializerMethodField()
    token = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id',
            'first_name',
            'last_name',
            'full_name',
            'email',
            'phone',
            'password',
            'token',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at', 'token']

    def get_full_name(self, obj):
        return f'{obj.first_name} {obj.last_name}'.strip()

    def get_token(self, obj):
        # Only return auth token immediately on user creation
        if self.context.get('include_token', False):
            token, _ = Token.objects.get_or_create(user=obj)
            return token.key
        return None

    def validate_email(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError('A user with this email address already exists.')
        return normalized

    def validate_phone(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Phone number cannot be empty.')
        if User.objects.filter(phone=cleaned).exists():
            raise serializers.ValidationError('A user with this phone number already exists.')
        return cleaned

    def create(self, validated_data):
        password = validated_data.pop('password', None)
        user = User.objects.create_user(password=password, **validated_data)
        Token.objects.get_or_create(user=user)
        return user
