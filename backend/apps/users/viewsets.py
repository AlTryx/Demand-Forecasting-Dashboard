from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, viewsets
from rest_framework import status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.decorators import action
from .serializers.user_serializer import UserSerializer
from .serializers.registration_serializer import RegistrationSerializer


class UserViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.action in ['registration']:
            return [AllowAny()]
        return [IsAuthenticated()]

    @extend_schema(
        request=RegistrationSerializer,
        responses={201: inline_serializer("Registered", {"message": serializers.CharField()}), 400: None},
        auth=[],
    )
    @action(detail=False, methods=['post'], url_path='registration')
    def registration(self, request):
        serializer = RegistrationSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message": "User created successfully!"}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(methods=['GET'], responses=UserSerializer)
    @extend_schema(methods=['PATCH'], request=UserSerializer, responses={200: UserSerializer, 400: None})
    @action(detail=False, methods=['get', 'patch'], url_path='me')
    def me(self, request):
        user = request.user

        if request.method == 'PATCH':
            serializer = UserSerializer(user, data=request.data, partial=True)
            if not serializer.is_valid():
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            serializer.save()

        else:
            serializer = UserSerializer(user)

        return Response(serializer.data)