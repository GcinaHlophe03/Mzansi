import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q


class Review(models.Model):
    class Status(models.TextChoices):
        PUBLISHED = "PUBLISHED", "Published"
        PENDING = "PENDING", "Pending Moderation"
        HIDDEN = "HIDDEN", "Hidden"
        REJECTED = "REJECTED", "Rejected"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    order_item = models.OneToOneField(
        "orders.OrderItem",
        on_delete=models.PROTECT,
        related_name="review",
        null=True,
        blank=True,
    )

    offering = models.ForeignKey(
        "offerings.Offering",
        on_delete=models.PROTECT,
        related_name="reviews",
        null=True,
        blank=True,
    )

    directory_store = models.ForeignKey(
        "stores.Store", on_delete=models.PROTECT, null=True, blank=True,
        related_name="directory_customer_reviews",
    )

    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reviews",
    )

    rating = models.PositiveSmallIntegerField()

    title = models.CharField(
        max_length=255,
        blank=True,
    )

    body = models.TextField(
        blank=True,
    )

    is_verified_transaction = models.BooleanField(
        default=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PUBLISHED,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "reviews_review"
        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(fields=["directory_store", "reviewer"], name="one_directory_review_per_customer"),
            models.CheckConstraint(
                condition=(
                    Q(directory_store__isnull=True, order_item__isnull=False, offering__isnull=False)
                    | Q(directory_store__isnull=False, order_item__isnull=True, offering__isnull=True,
                        is_verified_transaction=False)
                ),
                name="review_has_one_source",
            ),
            models.CheckConstraint(
                condition=Q(
                    rating__gte=1,
                    rating__lte=5,
                ),
                name="review_rating_between_1_and_5",
            ),
        ]

    def __str__(self):
        return (
            f"{self.directory_store or self.offering} - "
            f"{self.rating}/5"
        )


class ReviewReply(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    review = models.OneToOneField(
        Review,
        on_delete=models.CASCADE,
        related_name="seller_reply",
    )

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="review_replies",
    )

    body = models.TextField()

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "reviews_reply"


class OfferingRatingSummary(models.Model):
    offering = models.OneToOneField(
        "offerings.Offering",
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="rating_summary",
    )

    average_rating = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    review_count = models.PositiveIntegerField(
        default=0,
    )

    rating_1_count = models.PositiveIntegerField(
        default=0,
    )

    rating_2_count = models.PositiveIntegerField(
        default=0,
    )

    rating_3_count = models.PositiveIntegerField(
        default=0,
    )

    rating_4_count = models.PositiveIntegerField(
        default=0,
    )

    rating_5_count = models.PositiveIntegerField(
        default=0,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "reviews_offering_summary"