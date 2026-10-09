import uuid
from decimal import Decimal

from django.db import models


class VendorBalance(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    vendor = models.OneToOneField(
        "vendors.Vendor",
        on_delete=models.CASCADE,
        related_name="balance",
    )

    pending_balance = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    available_balance = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_vendor_balance"


class VendorLedgerEntry(models.Model):
    class EntryType(models.TextChoices):
        SALE = "SALE", "Sale"
        COMMISSION = (
            "COMMISSION",
            "Marketplace Commission",
        )
        RELEASE = "RELEASE", "Balance Release"
        REFUND = "REFUND", "Refund"
        PAYOUT = "PAYOUT", "Payout"
        ADJUSTMENT = "ADJUSTMENT", "Adjustment"

    class BalanceType(models.TextChoices):
        PENDING = "PENDING", "Pending"
        AVAILABLE = "AVAILABLE", "Available"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    vendor = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.PROTECT,
        related_name="ledger_entries",
    )

    entry_type = models.CharField(
        max_length=30,
        choices=EntryType.choices,
    )

    balance_type = models.CharField(
        max_length=20,
        choices=BalanceType.choices,
    )

    debit = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        default=0,
    )

    credit = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        default=0,
    )

    balance_after = models.DecimalField(
        max_digits=16,
        decimal_places=2,
    )

    reference_type = models.CharField(
        max_length=100,
    )

    reference_id = models.CharField(
        max_length=255,
    )

    description = models.CharField(
        max_length=255,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "finance_ledger_entry"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "vendor",
                    "entry_type",
                    "balance_type",
                    "reference_type",
                    "reference_id",
                ],
                name="unique_vendor_finance_entry",
            ),
        ]


class Payout(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "REQUESTED", "Requested"
        PROCESSING = "PROCESSING", "Processing"
        PAID = "PAID", "Paid"
        FAILED = "FAILED", "Failed"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    vendor = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.PROTECT,
        related_name="payouts",
    )

    amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
    )

    currency = models.CharField(
        max_length=3,
        default="ZAR",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.REQUESTED,
    )

    provider_reference = models.CharField(
        max_length=255,
        blank=True,
    )

    failure_reason = models.TextField(
        blank=True,
    )

    requested_at = models.DateTimeField(
        auto_now_add=True,
    )

    processed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        db_table = "finance_payout"