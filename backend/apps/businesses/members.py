from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.users.models import BusinessUser


def move_to_another_business(user, leaving):
    if user.active_business_id != leaving.id:
        return
    other = (
        BusinessUser.objects.filter(user=user, status=BusinessUser.Statuses.ACTIVE)
        .exclude(business=leaving)
        .order_by("created_at")
        .first()
    )
    user.active_business_id = other.business_id if other else None
    user.save(update_fields=["active_business"])


def change_target(actor, target):
    if target.role == BusinessUser.Roles.OWNER:
        raise PermissionDenied("The owner cannot be changed, suspended or removed.")
    if target.user_id == actor.user_id:
        raise PermissionDenied("You cannot do this to yourself.")


@transaction.atomic
def set_role(actor, target, role):
    change_target(actor, target)
    target.role = role
    target.save(update_fields=["role", "updated_at"])
    return target


@transaction.atomic
def suspend(actor, target):
    change_target(actor, target)
    if target.status == BusinessUser.Statuses.SUSPENDED:
        raise ValidationError("This member is already suspended.")
    target.status = BusinessUser.Statuses.SUSPENDED
    target.save(update_fields=["status", "updated_at"])
    move_to_another_business(target.user, target.business)
    return target


@transaction.atomic
def reactivate(actor, target):
    change_target(actor, target)
    if target.status == BusinessUser.Statuses.ACTIVE:
        raise ValidationError("This member is already active.")
    target.status = BusinessUser.Statuses.ACTIVE
    target.save(update_fields=["status", "updated_at"])
    return target


@transaction.atomic
def remove(actor, target):
    change_target(actor, target)
    user, business = target.user, target.business
    target.delete()
    move_to_another_business(user, business)
