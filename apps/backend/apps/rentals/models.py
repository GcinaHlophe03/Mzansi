import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.offerings.models import Offering

from apps.common.files.paths import (
    rental_evidence_upload_path,
)
from apps.common.files.storage import (
    private_storage,
)
from apps.common.files.validators import (
    validate_private_image,
)


class RentalOffering(models.Model):
    class PricingUnit(models.TextChoices):
        HOUR = "HOUR", "Hour"
        DAY = "DAY", "Day"
        WEEK = "WEEK", "Week"
        MONTH = "MONTH", "Month"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    offering = models.OneToOneField(
        Offering,
        on_delete=models.CASCADE,
        related_name="rental",
    )

    pricing_unit = models.CharField(
        max_length=20,
        choices=PricingUnit.choices,
        default=PricingUnit.DAY,
    )

    minimum_units = models.PositiveIntegerField(
        default=1,
    )

    maximum_units = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    security_deposit = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    late_fee_per_unit = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    pickup_required = models.BooleanField(
        default=True,
    )

    delivery_available = models.BooleanField(
        default=False,
    )

    class Meta:
        db_table = "rentals_offering"

    def clean(self):
        if (
            self.offering_id
            and self.offering.offering_type
            != Offering.OfferingType.RENTAL
        ):
            raise ValidationError(
                "RentalOffering requires "
                "a RENTAL Offering."
            )


class RentalUnit(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        MAINTENANCE = "MAINTENANCE", "Maintenance"
        RETIRED = "RETIRED", "Retired"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    rental = models.ForeignKey(
        RentalOffering,
        on_delete=models.CASCADE,
        related_name="units",
    )

    code = models.CharField(
        max_length=100,
    )

    serial_number = models.CharField(
        max_length=150,
        blank=True,
    )

    registration_number = models.CharField(
        max_length=100,
        blank=True,
    )

    condition_notes = models.TextField(
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.AVAILABLE,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    class Meta:
        db_table = "rentals_unit"

        constraints = [
            models.UniqueConstraint(
                fields=["rental", "code"],
                name="unique_rental_unit_code",
            ),
        ]


class RentalUnitBlock(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    unit = models.ForeignKey(
        RentalUnit,
        on_delete=models.CASCADE,
        related_name="blocks",
    )

    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()

    reason = models.CharField(
        max_length=255,
        blank=True,
    )

    class Meta:
        db_table = "rentals_unit_block"


class RentalHold(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        CONVERTED = "CONVERTED", "Converted"
        RELEASED = "RELEASED", "Released"
        EXPIRED = "EXPIRED", "Expired"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    rental = models.ForeignKey(
        RentalOffering,
        on_delete=models.CASCADE,
        related_name="holds",
    )

    unit = models.ForeignKey(
        RentalUnit,
        on_delete=models.CASCADE,
        related_name="holds",
    )

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="rental_holds",
    )

    start_at = models.DateTimeField()
    end_at = models.DateTimeField()

    billable_units = models.PositiveIntegerField()

    rental_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    deposit_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    expires_at = models.DateTimeField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "rentals_hold"


class RentalReservation(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        NO_SHOW = "NO_SHOW", "No Show"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    rental = models.ForeignKey(
        RentalOffering,
        on_delete=models.PROTECT,
        related_name="reservations",
    )

    unit = models.ForeignKey(
        RentalUnit,
        on_delete=models.PROTECT,
        related_name="reservations",
    )

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="rental_reservations",
    )

    start_at = models.DateTimeField()
    end_at = models.DateTimeField()

    pricing_unit = models.CharField(
        max_length=20,
    )

    billable_units = models.PositiveIntegerField()

    rental_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    deposit_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    total_due = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    currency = models.CharField(
        max_length=3,
        default="ZAR",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "rentals_reservation"

class RentalConditionEvidence(
    models.Model
):
    class EvidenceType(
        models.TextChoices
    ):
        PRE_RENTAL = (
            "PRE_RENTAL",
            "Pre-rental Condition",
        )

        POST_RENTAL = (
            "POST_RENTAL",
            "Post-rental Condition",
        )

        DAMAGE = (
            "DAMAGE",
            "Damage Evidence",
        )

        OTHER = (
            "OTHER",
            "Other Evidence",
        )

    class UploadedAs(
        models.TextChoices
    ):
        CUSTOMER = (
            "CUSTOMER",
            "Customer",
        )

        VENDOR = (
            "VENDOR",
            "Vendor",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    reservation = models.ForeignKey(
        RentalReservation,
        on_delete=models.CASCADE,
        related_name=(
            "condition_evidence"
        ),
    )

    evidence_type = models.CharField(
        max_length=30,
        choices=EvidenceType.choices,
    )

    file = models.ImageField(
    upload_to=(
        rental_evidence_upload_path
    ),
    storage=private_storage,
    validators=[
        validate_private_image,
    ],
    max_length=1024,
    null=True,
    blank=True,
)

    quarantined_upload = models.OneToOneField(
    "uploads.QuarantinedUpload",
    on_delete=models.PROTECT,
    null=True,
    blank=True,
    related_name=(
        "rental_condition_evidence"
    ),
)

    original_filename = models.CharField(
        max_length=255,
        blank=True,
    )

    mime_type = models.CharField(
    max_length=255,
    blank=True,
)

    file_size_bytes = (
    models.PositiveBigIntegerField(
        null=True,
        blank=True,
    )
)

    checksum_sha256 = models.CharField(
    max_length=64,
    blank=True,
)

    note = models.TextField(
        blank=True,
    )

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name=(
            "rental_condition_evidence"
        ),
    )

    uploaded_as = models.CharField(
        max_length=20,
        choices=UploadedAs.choices,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = (
            "rentals_condition_evidence"
        )

        ordering = [
            "created_at",
        ]

        indexes = [
            models.Index(
                fields=[
                    "reservation",
                    "evidence_type",
                ],
                name=(
                    "rental_evidence_type_idx"
                ),
            ),
        ]        