import datetime
import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone
from core.models import TimeStampedModel

class Business(TimeStampedModel):
    name = models.CharField(max_length=30, blank=False)
    owner = models.ForeignKey(
        'users.BusinessUser',
        on_delete=models.CASCADE,
        related_name='owned_businesses',
        null=True,
        blank=True,
    )

INVITABLE_ROLES = [("manager", "Manager"), ("employee", "Employee")]


def new_invitation_token():
    return secrets.token_urlsafe(32)


def invitation_expiry():
    return timezone.now() + datetime.timedelta(days=settings.INVITATION_VALID_DAYS)


class Invitation(TimeStampedModel):
    class Statuses(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        REVOKED = "revoked", "Revoked"

    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="invitations")
    email = models.EmailField()
    role = models.CharField(max_length=30, choices=INVITABLE_ROLES)
    token = models.CharField(max_length=64, unique=True, default=new_invitation_token)
    status = models.CharField(max_length=20, choices=Statuses.choices, default=Statuses.PENDING)
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    accepted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    expires_at = models.DateTimeField(default=invitation_expiry)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["business", "email"],
                condition=models.Q(status="pending"),
                name="one_pending_invitation_per_email",
            )
        ]

    @property
    def is_expired(self):
        return self.expires_at <= timezone.now()
