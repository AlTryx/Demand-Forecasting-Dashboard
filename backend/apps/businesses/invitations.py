from django.db import transaction
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.users.models import BusinessUser, User
from .models import Invitation


@transaction.atomic
def invite(business, inviter, membership, email, role):
    if membership.role != BusinessUser.Roles.OWNER and role != BusinessUser.Roles.EMPLOYEE:
        raise PermissionDenied("Managers can only invite employees.")
    if BusinessUser.objects.filter(business=business, user__email__iexact=email).exists():
        raise ValidationError({"email": "This person is already a member of this business."})
    pending = Invitation.objects.select_for_update().filter(
        business=business, email=email, status=Invitation.Statuses.PENDING
    )
    for existing in pending:
        if not existing.is_expired:
            raise ValidationError({"email": "This email already has a pending invitation."})
        existing.status = Invitation.Statuses.REVOKED
        existing.save(update_fields=["status", "updated_at"])
    return Invitation.objects.create(business=business, email=email, role=role, invited_by=inviter)


def find_pending(token):
    invitation = Invitation.objects.select_related("business").filter(token=token).first()
    if invitation is None:
        raise NotFound("This invitation link is not valid.")
    return invitation


def ensure_usable(invitation):
    if invitation.status == Invitation.Statuses.REVOKED:
        raise ValidationError("This invitation was cancelled.")
    if invitation.status == Invitation.Statuses.ACCEPTED:
        raise ValidationError("This invitation was already used.")
    if invitation.is_expired:
        raise ValidationError("This invitation has expired. Ask for a new one.")


@transaction.atomic
def accept(token, user):
    invitation = Invitation.objects.select_for_update().filter(token=token).first()
    if invitation is None:
        raise NotFound("This invitation link is not valid.")
    ensure_usable(invitation)
    if invitation.email.lower() != user.email.lower():
        raise PermissionDenied(
            f"This invitation was sent to {invitation.email}. Sign in with that account to accept it."
        )
    membership = BusinessUser.objects.filter(user=user, business=invitation.business).first()
    if membership is not None and membership.status == BusinessUser.Statuses.SUSPENDED:
        raise PermissionDenied("Your access to this business is suspended.")
    if membership is None:
        membership = BusinessUser.objects.create(user=user, business=invitation.business, role=invitation.role)
    invitation.status = Invitation.Statuses.ACCEPTED
    invitation.accepted_by = user
    invitation.save(update_fields=["status", "accepted_by", "updated_at"])
    User.objects.filter(pk=user.pk).update(active_business=invitation.business)
    user.active_business = invitation.business
    return membership
