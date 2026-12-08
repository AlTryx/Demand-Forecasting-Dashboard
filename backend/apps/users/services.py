from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import get_user_model

class UserService:
    @staticmethod
    def get_user(user_id):
        active_user = get_user_model()
        try:
            return active_user.objects.get(id=user_id)
        except active_user.DoesNotExist:
            return None
        except Exception as e:
            print(f"Error fetching user {user_id}: {e}")
            return None

    @staticmethod
    def create(validated_data):
        password = validated_data["password"]
        active_user = get_user_model()
        user = active_user.objects.create_user(
            username=validated_data["username"],
            password=password,
            email=validated_data["email"],
            first_name=validated_data["first_name"],
            last_name=validated_data["last_name"]
        )
        return user