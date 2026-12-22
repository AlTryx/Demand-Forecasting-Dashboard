from django.db import transaction
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.models import BusinessUser
from core.tenancy import BusinessScopedMixin, NoActiveBusiness, get_active_membership
from . import invitations, members
from .models import Business, Invitation
from .serializers import (
    BusinessCloseSerializer,
    BusinessCreateSerializer,
    BusinessListSerializer,
    BusinessMeSerializer,
    BusinessRenameSerializer,
    InvitationCreateSerializer,
    InvitationPreviewSerializer,
    InvitationSerializer,
    InvitationTokenSerializer,
    MemberRoleSerializer,
    MemberSerializer,
)


class BusinessViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    def _set_active_business(self, request, business):
        request.user.active_business = business
        request.user.save(update_fields=["active_business"])

    def _list_context(self, request):
        return {"active_business_id": request.user.active_business_id}

    @extend_schema(responses=BusinessListSerializer(many=True))
    def list(self, request):
        """All businesses this user is a member of, the active one first."""
        memberships = sorted(
            request.user.businessuser_set.select_related("business").filter(status=BusinessUser.Statuses.ACTIVE),
            key=lambda m: (m.business_id != request.user.active_business_id, m.business.name),
        )
        serializer = BusinessListSerializer(memberships, many=True, context=self._list_context(request))
        return Response(serializer.data)

    @extend_schema(request=BusinessCreateSerializer, responses={201: BusinessListSerializer, 400: None})
    @transaction.atomic
    def create(self, request):
        """Create a new business, make the current user its owner and switch to it."""
        serializer = BusinessCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        business = Business.objects.create(name=serializer.validated_data["name"], owner=None)
        business_user = BusinessUser.objects.create(
            user=request.user,
            business=business,
            role=BusinessUser.Roles.OWNER,
        )
        business.owner = business_user
        business.save(update_fields=["owner"])
        self._set_active_business(request, business)

        return Response(
            BusinessListSerializer(business_user, context=self._list_context(request)).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(
        request=None,
        parameters=[OpenApiParameter("id", int, OpenApiParameter.PATH)],
        responses={200: BusinessListSerializer, 404: None},
    )
    @action(detail=True, methods=["post"], url_path="activate")
    def activate(self, request, pk=None):
        """Switch the caller's active business to the given business id."""
        membership = (
            request.user.businessuser_set.select_related("business")
            .filter(business_id=pk, status=BusinessUser.Statuses.ACTIVE)
            .first()
        )
        if membership is None:
            return Response(
                {"detail": "You are not a member of this business."},
                status=status.HTTP_404_NOT_FOUND,
            )

        self._set_active_business(request, membership.business)
        return Response(BusinessListSerializer(membership, context=self._list_context(request)).data)

    @extend_schema(responses=BusinessMeSerializer)
    @action(detail=False, methods=["get"], url_path="me")
    def me(self, request):
        """Returns the currently active business for this user."""
        membership = get_active_membership(request)
        if membership is None:
            raise NoActiveBusiness()
        return Response(BusinessMeSerializer(membership).data)


class CurrentBusinessViewSet(BusinessScopedMixin, viewsets.GenericViewSet):
    serializer_class = BusinessRenameSerializer
    owner_actions = frozenset({"partial_update", "destroy"})

    @extend_schema(request=BusinessRenameSerializer, responses={200: BusinessMeSerializer, 400: None, 403: None})
    def partial_update(self, request):
        """Rename the active business. Owner only."""
        serializer = BusinessRenameSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        business = self.business
        business.name = serializer.validated_data["name"]
        business.save(update_fields=["name", "updated_at"])
        return Response(BusinessMeSerializer(self.membership).data)

    @extend_schema(request=BusinessCloseSerializer, responses={204: None, 400: None, 403: None})
    @transaction.atomic
    def destroy(self, request):
        """Permanently delete the active business and everything in it. The exact name must be sent as confirm_name. Owner only."""
        serializer = BusinessCloseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        business = self.business
        if serializer.validated_data["confirm_name"] != business.name:
            raise ValidationError({"confirm_name": "Type the exact business name to confirm."})
        member_ids = list(business.businessuser_set.values_list("user_id", flat=True))
        business.delete()
        for user in request.user.__class__.objects.filter(id__in=member_ids, active_business__isnull=True):
            other = (
                BusinessUser.objects.filter(user=user, status=BusinessUser.Statuses.ACTIVE)
                .order_by("created_at")
                .first()
            )
            if other:
                user.active_business_id = other.business_id
                user.save(update_fields=["active_business"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class MemberViewSet(BusinessScopedMixin, viewsets.GenericViewSet):
    serializer_class = MemberSerializer
    queryset = BusinessUser.objects.none()
    manager_actions = frozenset({"list"})
    owner_actions = frozenset({"partial_update", "destroy", "suspend", "reactivate"})

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return BusinessUser.objects.none()
        return BusinessUser.objects.select_related("user").filter(business=self.business).order_by("created_at")

    @extend_schema(responses=MemberSerializer(many=True))
    def list(self, request):
        """Everyone who belongs to the active business, suspended members included. Owner and manager only."""
        return Response(MemberSerializer(self.get_queryset(), many=True, context={"request": request}).data)

    @extend_schema(request=MemberRoleSerializer, responses={200: MemberSerializer, 400: None, 403: None, 404: None})
    def partial_update(self, request, pk=None):
        """Change a member's role to manager or employee. Owner only; the owner's own role is fixed."""
        serializer = MemberRoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = members.set_role(self.membership, self.get_object(), serializer.validated_data["role"])
        return Response(MemberSerializer(target, context={"request": request}).data)

    @extend_schema(responses={204: None, 403: None, 404: None})
    def destroy(self, request, pk=None):
        """Remove a member from the business. Owner only."""
        members.remove(self.membership, self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=None, responses={200: MemberSerializer, 400: None, 403: None, 404: None})
    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        """Block a member from the business without deleting them. Owner only."""
        target = members.suspend(self.membership, self.get_object())
        return Response(MemberSerializer(target, context={"request": request}).data)

    @extend_schema(request=None, responses={200: MemberSerializer, 400: None, 403: None, 404: None})
    @action(detail=True, methods=["post"])
    def reactivate(self, request, pk=None):
        """Give a suspended member their access back. Owner only."""
        target = members.reactivate(self.membership, self.get_object())
        return Response(MemberSerializer(target, context={"request": request}).data)


class InvitationViewSet(BusinessScopedMixin, viewsets.GenericViewSet):
    serializer_class = InvitationSerializer
    queryset = Invitation.objects.none()
    manager_actions = frozenset({"list", "create", "destroy"})

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Invitation.objects.none()
        return Invitation.objects.select_related("invited_by").filter(
            business=self.business, status=Invitation.Statuses.PENDING
        )

    @extend_schema(responses=InvitationSerializer(many=True))
    def list(self, request):
        """Invitations that were sent and not yet accepted or cancelled. Owner and manager only."""
        return Response(InvitationSerializer(self.get_queryset().order_by("-created_at"), many=True).data)

    @extend_schema(request=InvitationCreateSerializer, responses={201: InvitationSerializer, 400: None, 403: None})
    def create(self, request):
        """Invite someone by email. The response carries a token to share as /invite?token=. Managers may only invite employees."""
        serializer = InvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invitation = invitations.invite(
            self.business,
            request.user,
            self.membership,
            serializer.validated_data["email"],
            serializer.validated_data["role"],
        )
        return Response(InvitationSerializer(invitation).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={204: None, 404: None})
    def destroy(self, request, pk=None):
        """Cancel a pending invitation so its link stops working."""
        invitation = self.get_object()
        invitation.status = Invitation.Statuses.REVOKED
        invitation.save(update_fields=["status", "updated_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class InvitationPreviewView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        parameters=[OpenApiParameter("token", str, OpenApiParameter.QUERY, required=True)],
        responses={200: InvitationPreviewSerializer, 404: None},
    )
    def get(self, request):
        """What an invitation link is for, so the page can say who invited you before you sign in."""
        token = request.query_params.get("token", "")
        invitation = Invitation.objects.select_related("business").filter(token=token).first()
        if invitation is None:
            raise NotFound("This invitation link is not valid.")
        return Response(
            InvitationPreviewSerializer(
                {
                    "business_name": invitation.business.name,
                    "role": invitation.role,
                    "email": invitation.email,
                    "status": invitation.status,
                    "is_expired": invitation.is_expired,
                }
            ).data
        )


class InvitationAcceptView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=InvitationTokenSerializer,
        responses={200: BusinessListSerializer, 400: None, 403: None, 404: None},
    )
    def post(self, request):
        """Join the business an invitation was sent for. The signed-in account must use the invited email."""
        serializer = InvitationTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = invitations.accept(serializer.validated_data["token"], request.user)
        return Response(
            BusinessListSerializer(membership, context={"active_business_id": membership.business_id}).data
        )
