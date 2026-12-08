from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from ..services import UserService

class RegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = get_user_model()
        fields = ('username', 'first_name', 'last_name', 'email', 'password', )
        extra_kwargs = {"password": {"write_only": True}}

    def validate(self, attrs):
        details = {key: value for key, value in attrs.items() if key != "password"}
        try:
            validate_password(attrs["password"], get_user_model()(**details))
        except ValidationError as error:
            raise serializers.ValidationError({"password": error.messages})
        return attrs

    def create(self, validated_data):
        return UserService.create(validated_data)