import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q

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

    Those capabilities will be represented through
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

    Historical orders will eventually store address
    snapshots rather than depending directly on this model.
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