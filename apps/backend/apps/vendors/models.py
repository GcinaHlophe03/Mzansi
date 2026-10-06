import uuid

from django.conf import settings
from django.db import models


class Vendor(models.Model):
    """
    A legal or commercial entity operating on
    Mzansi Marketplace.

    A Vendor is not the same thing as a Store.

    Example:

        Vendor:
            ABC Holdings (Pty) Ltd

        Stores:
            ABC Electronics
            ABC Gaming
    """

    class BusinessType(models.TextChoices):
        SOLE_PROPRIETOR = (
            "SOLE_PROPRIETOR",
            "Sole Proprietor",
        )

        PRIVATE_COMPANY = (
            "PRIVATE_COMPANY",
            "Private Company",
        )

        CLOSE_CORPORATION = (
            "CLOSE_CORPORATION",
            "Close Corporation",
        )

        PARTNERSHIP = (
            "PARTNERSHIP",
            "Partnership",
        )

        NON_PROFIT = (
            "NON_PROFIT",
            "Non-Profit",
        )

        OTHER = (
            "OTHER",
            "Other",
        )

    class Status(models.TextChoices):
        DRAFT = (
            "DRAFT",
            "Draft",
        )

        ACTIVE = (
            "ACTIVE",
            "Active",
        )

        RESTRICTED = (
            "RESTRICTED",
            "Restricted",
        )

        SUSPENDED = (
            "SUSPENDED",
            "Suspended",
        )

        CLOSED = (
            "CLOSED",
            "Closed",
        )

    class VerificationStatus(models.TextChoices):
        NOT_SUBMITTED = (
            "NOT_SUBMITTED",
            "Not Submitted",
        )

        PENDING = (
            "PENDING",
            "Pending Review",
        )

        VERIFIED = (
            "VERIFIED",
            "Verified",
        )

        REJECTED = (
            "REJECTED",
            "Rejected",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    legal_name = models.CharField(
        max_length=255,
    )

    trading_name = models.CharField(
        max_length=255,
        blank=True,
    )

    business_type = models.CharField(
        max_length=30,
        choices=BusinessType.choices,
        default=BusinessType.SOLE_PROPRIETOR,
    )

    registration_number = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
    )

    tax_number = models.CharField(
        max_length=100,
        blank=True,
    )

    support_email = models.EmailField(
        blank=True,
    )

    support_phone = models.CharField(
        max_length=32,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    verification_status = models.CharField(
        max_length=30,
        choices=VerificationStatus.choices,
        default=VerificationStatus.NOT_SUBMITTED,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_vendors",
    )

    verified_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "vendors_vendor"

        ordering = [
            "-created_at",
        ]

        indexes = [
            models.Index(
                fields=["status"],
                name="vendor_status_idx",
            ),
            models.Index(
                fields=["verification_status"],
                name="vendor_verify_idx",
            ),
        ]

    def __str__(self):
        if self.trading_name:
            return self.trading_name

        return self.legal_name


class VendorMembership(models.Model):
    """
    Relationship between a User and Vendor.

    The user's vendor role belongs here rather than
    directly on the User model.
    """

    class Role(models.TextChoices):
        OWNER = (
            "OWNER",
            "Owner",
        )

        ADMIN = (
            "ADMIN",
            "Administrator",
        )

        MANAGER = (
            "MANAGER",
            "Manager",
        )

        CATALOG_MANAGER = (
            "CATALOG_MANAGER",
            "Catalog Manager",
        )

        INVENTORY_MANAGER = (
            "INVENTORY_MANAGER",
            "Inventory Manager",
        )

        ORDER_MANAGER = (
            "ORDER_MANAGER",
            "Order Manager",
        )

        FINANCE = (
            "FINANCE",
            "Finance",
        )

        SUPPORT = (
            "SUPPORT",
            "Customer Support",
        )

        STAFF = (
            "STAFF",
            "Staff",
        )

    class Status(models.TextChoices):
        INVITED = (
            "INVITED",
            "Invited",
        )

        ACTIVE = (
            "ACTIVE",
            "Active",
        )

        SUSPENDED = (
            "SUSPENDED",
            "Suspended",
        )

        REMOVED = (
            "REMOVED",
            "Removed",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.CASCADE,
        related_name="memberships",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="vendor_memberships",
    )

    role = models.CharField(
        max_length=30,
        choices=Role.choices,
        default=Role.STAFF,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.INVITED,
    )

    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="vendor_invitations_sent",
    )

    joined_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "vendors_membership"

        ordering = [
            "vendor",
            "role",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "vendor",
                    "user",
                ],
                name="unique_vendor_user_membership",
            ),
        ]

        indexes = [
            models.Index(
                fields=[
                    "vendor",
                    "status",
                ],
                name="vendor_member_status_idx",
            ),
            models.Index(
                fields=[
                    "user",
                    "status",
                ],
                name="user_vendor_status_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.user.email} - "
            f"{self.vendor} ({self.role})"
        )