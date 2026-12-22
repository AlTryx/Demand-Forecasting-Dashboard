from django.urls import include, path
from rest_framework.routers import DefaultRouter, SimpleRouter

from .viewsets import (
    BusinessViewSet,
    CurrentBusinessViewSet,
    InvitationAcceptView,
    InvitationPreviewView,
    InvitationViewSet,
    MemberViewSet,
)

members = SimpleRouter()
members.register(r"members", MemberViewSet, basename="member")
members.register(r"invitations", InvitationViewSet, basename="invitation")

businesses = DefaultRouter()
businesses.register(r"", BusinessViewSet, basename="business")

urlpatterns = [
    path("current/", CurrentBusinessViewSet.as_view({"patch": "partial_update", "delete": "destroy"})),
    path("invitations/preview/", InvitationPreviewView.as_view(), name="invitation-preview"),
    path("invitations/accept/", InvitationAcceptView.as_view(), name="invitation-accept"),
    path("", include(members.urls)),
    path("", include(businesses.urls)),
]
