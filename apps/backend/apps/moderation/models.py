import uuid

from django.conf import settings
from django.db import models


class Report(models.Model):
    class TargetType(models.TextChoices):
        USER = "USER", "User"
        VENDOR = "VENDOR", "Vendor"
        STORE = "STORE", "Store"
        OFFERING = "OFFERING", "Offering"
        REVIEW = "REVIEW", "Review"
        MESSAGE = "MESSAGE", "Message"

    class Reason(models.TextChoices):
        FRAUD = "FRAUD", "Fraud"
        HARASSMENT = "HARASSMENT", "Harassment"
        COUNTERFEIT = "COUNTERFEIT", "Counterfeit"
        PROHIBITED = (
            "PROHIBITED",
            "Prohibited Item/Service",
        )
        MISLEADING = "MISLEADING", "Misleading"
        SPAM = "SPAM", "Spam"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        UNDER_REVIEW = (
            "UNDER_REVIEW",
            "Under Review",
        )
        RESOLVED = "RESOLVED", "Resolved"
        DISMISSED = "DISMISSED", "Dismissed"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="submitted_reports",
    )

    target_type = models.CharField(
        max_length=30,
        choices=TargetType.choices,
    )

    target_id = models.UUIDField()

    target_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    reason = models.CharField(
        max_length=30,
        choices=Reason.choices,
    )

    description = models.TextField(
        blank=True,
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.OPEN,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "moderation_report"
        ordering = ["-created_at"]


class ModerationCase(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        INVESTIGATING = (
            "INVESTIGATING",
            "Investigating",
        )
        RESOLVED = "RESOLVED", "Resolved"
        CLOSED = "CLOSED", "Closed"

    class Priority(models.TextChoices):
        LOW = "LOW", "Low"
        NORMAL = "NORMAL", "Normal"
        HIGH = "HIGH", "High"
        CRITICAL = "CRITICAL", "Critical"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    report = models.OneToOneField(
        Report,
        on_delete=models.PROTECT,
        related_name="case",
    )

    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="moderation_cases",
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.OPEN,
    )

    priority = models.CharField(
        max_length=20,
        choices=Priority.choices,
        default=Priority.NORMAL,
    )

    resolution_note = models.TextField(
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "moderation_case"


class ModerationAction(models.Model):
    class ActionType(models.TextChoices):
        WARNING = "WARNING", "Warning"
        HIDE_OFFERING = (
            "HIDE_OFFERING",
            "Hide Offering",
        )
        HIDE_REVIEW = (
            "HIDE_REVIEW",
            "Hide Review",
        )
        SUSPEND_VENDOR = (
            "SUSPEND_VENDOR",
            "Suspend Vendor",
        )
        RESTORE = "RESTORE", "Restore"
        NO_ACTION = "NO_ACTION", "No Action"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    case = models.ForeignKey(
        ModerationCase,
        on_delete=models.CASCADE,
        related_name="actions",
    )

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="moderation_actions",
    )

    action_type = models.CharField(
        max_length=30,
        choices=ActionType.choices,
    )

    reason = models.TextField(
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
        db_table = "moderation_action"


class Dispute(models.Model):
    class DisputeType(models.TextChoices):
        ITEM_NOT_RECEIVED = (
            "ITEM_NOT_RECEIVED",
            "Item Not Received",
        )
        ITEM_NOT_AS_DESCRIBED = (
            "ITEM_NOT_AS_DESCRIBED",
            "Item Not As Described",
        )
        SERVICE_ISSUE = (
            "SERVICE_ISSUE",
            "Service Issue",
        )
        BOOKING = "BOOKING", "Booking"
        RENTAL = "RENTAL", "Rental"
        DAMAGE = "DAMAGE", "Damage"
        REFUND = "REFUND", "Refund"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        VENDOR_RESPONSE = (
            "VENDOR_RESPONSE",
            "Awaiting Vendor Response",
        )
        UNDER_REVIEW = (
            "UNDER_REVIEW",
            "Under Review",
        )
        RESOLVED_CUSTOMER = (
            "RESOLVED_CUSTOMER",
            "Resolved for Customer",
        )
        RESOLVED_VENDOR = (
            "RESOLVED_VENDOR",
            "Resolved for Vendor",
        )
        CLOSED = "CLOSED", "Closed"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="disputes",
    )

    seller_order = models.ForeignKey(
        "orders.SellerOrder",
        on_delete=models.PROTECT,
        related_name="disputes",
    )

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="customer_disputes",
    )

    vendor = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.PROTECT,
        related_name="disputes",
    )

    dispute_type = models.CharField(
        max_length=40,
        choices=DisputeType.choices,
    )

    description = models.TextField()

    disputed_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.OPEN,
    )

    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_disputes",
    )

    resolution_note = models.TextField(
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "moderation_dispute"


class DisputeEvidence(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    dispute = models.ForeignKey(
        Dispute,
        on_delete=models.CASCADE,
        related_name="evidence",
    )

    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="dispute_evidence",
    )

    description = models.TextField(
        blank=True,
    )

    file = models.FileField(
        upload_to="disputes/evidence/",
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "moderation_dispute_evidence"