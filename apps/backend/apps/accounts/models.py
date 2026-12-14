import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q
from django.utils import timezone

from .managers import UserManager


class User(AbstractUser):
    """
    Core identity for every Mzansi Marketplace user.

    A User does not have a permanent global role such as
    CUSTOMER or SELLER.

    The same person may:
    - purchase products,
    - book services,
    - own a vendor,
    - work for another vendor,
    - or become marketplace staff.

    Those capabilities are represented through
    relationships and permissions.
    """

    class AccountStatus(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        RESTRICTED = "RESTRICTED", "Restricted"
        SUSPENDED = "SUSPENDED", "Suspended"
        CLOSED = "CLOSED", "Closed"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    # Remove Django's username field.
    username = None

    email = models.EmailField(
        unique=True,
    )

    phone_number = models.CharField(
        max_length=32,
        blank=True,
    )

    account_status = models.CharField(
        max_length=20,
        choices=AccountStatus.choices,
        default=AccountStatus.ACTIVE,
    )

    clerk_subject = models.CharField(max_length=128, unique=True, null=True, blank=True, editable=False)

    business_signup = models.BooleanField(default=False)
    terms_accepted_at = models.DateTimeField(null=True, blank=True, editable=False)

    email_verified = models.BooleanField(
        default=False,
    )

    phone_verified = models.BooleanField(
        default=False,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        db_table = "accounts_user"

        ordering = [
            "-date_joined",
        ]

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()

        super().save(
            *args,
            **kwargs,
        )


class Address(models.Model):
    """
    Reusable address belonging to a Mzansi user.

    Historical orders store address snapshots rather than
    depending directly on this model.
    """

    class AddressType(models.TextChoices):
        HOME = "HOME", "Home"
        WORK = "WORK", "Work"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="addresses",
    )

    address_type = models.CharField(
        max_length=20,
        choices=AddressType.choices,
        default=AddressType.HOME,
    )

    label = models.CharField(
        max_length=100,
        blank=True,
    )

    recipient_name = models.CharField(
        max_length=255,
    )

    phone_number = models.CharField(
        max_length=32,
        blank=True,
    )

    address_line_1 = models.CharField(
        max_length=255,
    )

    address_line_2 = models.CharField(
        max_length=255,
        blank=True,
    )

    suburb = models.CharField(
        max_length=150,
        blank=True,
    )

    city = models.CharField(
        max_length=150,
    )

    province = models.CharField(
        max_length=150,
    )

    postal_code = models.CharField(
        max_length=20,
    )

    country = models.CharField(
        max_length=2,
        default="ZA",
    )

    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
    )

    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
    )

    is_default_shipping = models.BooleanField(
        default=False,
    )

    is_default_billing = models.BooleanField(
        default=False,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "accounts_address"

        ordering = [
            "-is_default_shipping",
            "-created_at",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(
                    is_default_shipping=True,
                ),
                name="unique_default_shipping_address_per_user",
            ),
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(
                    is_default_billing=True,
                ),
                name="unique_default_billing_address_per_user",
            ),
        ]

    def __str__(self):
        return (
            f"{self.recipient_name} - "
            f"{self.city}"
        )

    def save(self, *args, **kwargs):
        """
        Automatically remove the previous default when
        another address becomes the default.
        """

        if self.user_id:
            if self.is_default_shipping:
                Address.objects.filter(
                    user_id=self.user_id,
                    is_default_shipping=True,
                ).exclude(
                    pk=self.pk,
                ).update(
                    is_default_shipping=False,
                )

            if self.is_default_billing:
                Address.objects.filter(
                    user_id=self.user_id,
                    is_default_billing=True,
                ).exclude(
                    pk=self.pk,
                ).update(
                    is_default_billing=False,
                )

        super().save(
            *args,
            **kwargs,
        )


class RefreshTokenRecord(models.Model):
    """
    Server-side record for issued refresh JWTs.

    Access tokens are short-lived and are not persisted.
    Refresh tokens are recorded so they can be rotated,
    revoked and invalidated.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    jti = models.UUIDField(
        unique=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="refresh_tokens",
    )

    expires_at = models.DateTimeField()

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    last_used_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    user_agent = models.CharField(
        max_length=500,
        blank=True,
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "accounts_refresh_token"

        indexes = [
            models.Index(
                fields=[
                    "user",
                    "revoked_at",
                ],
                name="account_refresh_user_idx",
            ),
        ]

    @property
    def is_valid(self):
        return (
            self.revoked_at is None
            and self.expires_at > timezone.now()
        )

    def __str__(self):
        return (
            f"{self.user.email} - "
            f"{self.jti}"
        )


class AccountActionToken(models.Model):
    """
    One-use account security token.

    Used for actions such as:
    - email verification
    - password reset

    The raw token is never stored in the database.
    Only its hash is persisted.
    """

    class TokenType(models.TextChoices):
        VERIFY_EMAIL = (
            "VERIFY_EMAIL",
            "Verify Email",
        )

        PASSWORD_RESET = (
            "PASSWORD_RESET",
            "Password Reset",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="account_action_tokens",
    )

    token_type = models.CharField(
        max_length=30,
        choices=TokenType.choices,
    )

    token_hash = models.CharField(
        max_length=64,
        unique=True,
    )

    expires_at = models.DateTimeField()

    used_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "accounts_action_token"

        indexes = [
            models.Index(
                fields=[
                    "user",
                    "token_type",
                    "used_at",
                ],
                name="account_action_user_idx",
            ),
        ]

    @property
    def is_valid(self):
        return (
            self.used_at is None
            and self.expires_at > timezone.now()
        )

    def __str__(self):
        return (
            f"{self.user.email} - "
            f"{self.token_type}"
        )


class PhoneOTPChallenge(models.Model):
    """
    Short-lived OTP challenge used to verify a user's
    phone number.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="phone_otp_challenges",
    )

    phone_number = models.CharField(
        max_length=32,
    )

    code_hash = models.CharField(
        max_length=64,
    )

    attempts = models.PositiveIntegerField(
        default=0,
    )

    max_attempts = models.PositiveIntegerField(
        default=5,
    )

    expires_at = models.DateTimeField()

    verified_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "accounts_phone_otp"

        indexes = [
            models.Index(
                fields=[
                    "user",
                    "expires_at",
                ],
                name="account_phone_otp_user_idx",
            ),
        ]

    @property
    def is_expired(self):
        return (
            self.expires_at
            <= timezone.now()
        )

    @property
    def is_verified(self):
        return (
            self.verified_at
            is not None
        )

    def __str__(self):
        return (
            f"{self.user.email} - "
            f"{self.phone_number}"
        )


class SecurityEvent(models.Model):
    """
    Immutable-ish security audit trail for important
    account actions.
    """

    class EventType(models.TextChoices):
        REGISTERED = (
            "REGISTERED",
            "Registered",
        )

        LOGIN_SUCCESS = (
            "LOGIN_SUCCESS",
            "Login Success",
        )

        LOGIN_FAILED = (
            "LOGIN_FAILED",
            "Login Failed",
        )

        LOGOUT = (
            "LOGOUT",
            "Logout",
        )

        TOKEN_REFRESHED = (
            "TOKEN_REFRESHED",
            "Token Refreshed",
        )

        EMAIL_VERIFIED = (
            "EMAIL_VERIFIED",
            "Email Verified",
        )

        PHONE_VERIFIED = (
            "PHONE_VERIFIED",
            "Phone Verified",
        )

        PASSWORD_RESET_REQUESTED = (
            "PASSWORD_RESET_REQUESTED",
            "Password Reset Requested",
        )

        PASSWORD_RESET = (
            "PASSWORD_RESET",
            "Password Reset",
        )

        PASSWORD_CHANGED = (
            "PASSWORD_CHANGED",
            "Password Changed",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="security_events",
    )

    event_type = models.CharField(
        max_length=50,
        choices=EventType.choices,
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
    )

    user_agent = models.CharField(
        max_length=500,
        blank=True,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "accounts_security_event"

        ordering = [
            "-created_at",
        ]

        indexes = [
            models.Index(
                fields=[
                    "user",
                    "event_type",
                    "created_at",
                ],
                name="account_security_user_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.event_type} - "
            f"{self.created_at}"
        )