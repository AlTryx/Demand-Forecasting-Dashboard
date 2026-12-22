from rest_framework import serializers
from apps.users.models import BusinessUser
from .models import INVITABLE_ROLES, Business, Invitation


class BusinessMeSerializer(serializers.ModelSerializer):
    """Returns the active business for the authenticated user."""

    id = serializers.IntegerField(source="business.id")
    name = serializers.CharField(source="business.name")
    created_at = serializers.DateTimeField(source="business.created_at")
    current_user_role = serializers.CharField(source="role")
    owner_name = serializers.SerializerMethodField()

    class Meta:
        model = BusinessUser
        fields = ["id", "name", "created_at", "current_user_role", "owner_name"]

    def get_owner_name(self, obj: BusinessUser) -> str | None:
        owner_bu = obj.business.owner
        if owner_bu and owner_bu.user:
            u = owner_bu.user
            full_name = f"{u.first_name} {u.last_name}".strip()
            return full_name or u.username
        return None


class BusinessListSerializer(serializers.ModelSerializer):
    """One entry per business the authenticated user is a member of."""

    id = serializers.IntegerField(source="business.id")
    name = serializers.CharField(source="business.name")
    created_at = serializers.DateTimeField(source="business.created_at")
    role = serializers.CharField()
    is_active = serializers.SerializerMethodField()

    class Meta:
        model = BusinessUser
        fields = ["id", "name", "role", "is_active", "created_at"]

    def get_is_active(self, obj: BusinessUser) -> bool:
        return obj.business_id == self.context.get("active_business_id")


class BusinessCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=30)


class BusinessRenameSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=30)


class BusinessCloseSerializer(serializers.Serializer):
    confirm_name = serializers.CharField()


class MemberSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source="user.id")
    name = serializers.SerializerMethodField()
    email = serializers.EmailField(source="user.email")
    is_you = serializers.SerializerMethodField()

    class Meta:
        model = BusinessUser
        fields = ["id", "user_id", "name", "email", "role", "status", "is_you"]

    def get_name(self, obj: BusinessUser) -> str:
        full_name = f"{obj.user.first_name} {obj.user.last_name}".strip()
        return full_name or obj.user.username

    def get_is_you(self, obj: BusinessUser) -> bool:
        return obj.user_id == self.context["request"].user.id


class MemberRoleSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=INVITABLE_ROLES)


class InvitationSerializer(serializers.ModelSerializer):
    is_expired = serializers.BooleanField(read_only=True)
    invited_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Invitation
        fields = ["id", "email", "role", "token", "status", "expires_at", "is_expired", "invited_by_name", "created_at"]

    def get_invited_by_name(self, obj: Invitation) -> str | None:
        return obj.invited_by.username if obj.invited_by else None


class InvitationCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=INVITABLE_ROLES)

    def validate_email(self, value):
        return value.strip().lower()


class InvitationTokenSerializer(serializers.Serializer):
    token = serializers.CharField()


class InvitationPreviewSerializer(serializers.Serializer):
    business_name = serializers.CharField()
    role = serializers.CharField()
    email = serializers.EmailField()
    status = serializers.CharField()
    is_expired = serializers.BooleanField()
