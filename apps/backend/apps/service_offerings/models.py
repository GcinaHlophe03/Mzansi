import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.offerings.models import Offering


class Service(models.Model):
    class DeliveryMode(models.TextChoices):
        ONLINE = "ONLINE", "Online"
        PROVIDER_LOCATION = (
            "PROVIDER_LOCATION",
            "Provider Location",
        )
        CUSTOMER_LOCATION = (
            "CUSTOMER_LOCATION",
            "Customer Location",
        )
        HYBRID = "HYBRID", "Hybrid"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    offering = models.OneToOneField(
        Offering,
        on_delete=models.CASCADE,
        related_name="service",
    )

    delivery_mode = models.CharField(
        max_length=30,
        choices=DeliveryMode.choices,
        default=DeliveryMode.PROVIDER_LOCATION,
    )

    estimated_duration_minutes = (
        models.PositiveIntegerField(
            null=True,
            blank=True,
        )
    )

    estimated_completion_days = (
        models.PositiveIntegerField(
            null=True,
            blank=True,
        )
    )

    max_active_jobs = (
        models.PositiveIntegerField(
            null=True,
            blank=True,
            help_text="Blank means unlimited.",
        )
    )

    accepting_new_work = models.BooleanField(
        default=True,
    )

    accepts_quote_requests = models.BooleanField(
        default=False,
    )

    requires_customer_address = (
        models.BooleanField(
            default=False,
        )
    )

    service_radius_km = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
    )

    instructions = models.TextField(
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "services_service"

    def clean(self):
        super().clean()

        allowed = {
            Offering.OfferingType.SERVICE,
            Offering.OfferingType.BOOKABLE_SERVICE,
        }

        if (
            self.offering_id
            and self.offering.offering_type
            not in allowed
        ):
            raise ValidationError(
                {
                    "offering": (
                        "Service requires a SERVICE or "
                        "BOOKABLE_SERVICE Offering."
                    )
                }
            )

    def __str__(self):
        return self.offering.title


class ServiceArea(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    service = models.ForeignKey(
        Service,
        on_delete=models.CASCADE,
        related_name="service_areas",
    )

    country = models.CharField(
        max_length=2,
        default="ZA",
    )

    province = models.CharField(
        max_length=150,
        blank=True,
    )

    city = models.CharField(
        max_length=150,
        blank=True,
    )

    postal_code = models.CharField(
        max_length=20,
        blank=True,
    )

    is_active = models.BooleanField(
        default=True,
    )

    class Meta:
        db_table = "services_area"


class ServicePackage(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    service = models.ForeignKey(
        Service,
        on_delete=models.CASCADE,
        related_name="packages",
    )

    name = models.CharField(
        max_length=150,
    )

    description = models.TextField(
        blank=True,
    )

    price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    estimated_completion_days = (
        models.PositiveIntegerField(
            null=True,
            blank=True,
        )
    )

    sort_order = models.PositiveIntegerField(
        default=0,
    )

    is_active = models.BooleanField(
        default=True,
    )

    class Meta:
        db_table = "services_package"

        ordering = [
            "sort_order",
            "price",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "service",
                    "name",
                ],
                name="unique_service_package_name",
            ),

            models.CheckConstraint(
                condition=Q(price__gte=0),
                name="service_package_price_non_negative",
            ),
        ]