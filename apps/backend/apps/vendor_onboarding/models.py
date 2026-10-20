import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.vendors.models import Vendor


class VendorOnboardingApplication(models.Model):
    """
    Represents a vendor verification/onboarding process.

    A vendor can have historical applications, but
    only one current application at a time.
    """

    class Status(models.TextChoices):
        DRAFT = (
            "DRAFT",
            "Draft",
        )

        ACTION_REQUIRED = (
            "ACTION_REQUIRED",
            "Action Required",
        )

        SUBMITTED = (
            "SUBMITTED",
            "Submitted",
        )

        UNDER_REVIEW = (
            "UNDER_REVIEW",
            "Under Review",
        )

        APPROVED = (
            "APPROVED",
            "Approved",
        )

        REJECTED = (
            "REJECTED",
            "Rejected",
        )

        WITHDRAWN = (
            "WITHDRAWN",
            "Withdrawn",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.CASCADE,
        related_name="onboarding_applications",
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    is_current = models.BooleanField(
        default=True,
    )

    business_description = models.TextField(
        blank=True,
    )

    website_url = models.URLField(
        blank=True,
    )

    industry = models.CharField(
        max_length=150,
        blank=True,
    )

    submitted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    review_started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="vendor_onboarding_applications_created",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "vendor_onboarding_application"

        ordering = [
            "-created_at",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["vendor"],
                condition=Q(
                    is_current=True,
                ),
                name="unique_current_vendor_onboarding",
            ),
        ]

        indexes = [
            models.Index(
                fields=[
                    "status",
                ],
                name="vendor_onboard_status_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.vendor} - "
            f"{self.status}"
        )


class VendorAddress(models.Model):
    """
    Business/legal addresses belonging to a Vendor.

    This intentionally does not reuse accounts.Address.

    User addresses belong to people.
    Vendor addresses belong to businesses.
    """

    class AddressType(models.TextChoices):
        REGISTERED = (
            "REGISTERED",
            "Registered Address",
        )

        TRADING = (
            "TRADING",
            "Trading Address",
        )

        RETURNS = (
            "RETURNS",
            "Returns Address",
        )

        BILLING = (
            "BILLING",
            "Billing Address",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.CASCADE,
        related_name="business_addresses",
    )

    address_type = models.CharField(
        max_length=20,
        choices=AddressType.choices,
    )

    recipient_or_business_name = models.CharField(
        max_length=255,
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

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "vendor_onboarding_address"

        ordering = [
            "address_type",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "vendor",
                    "address_type",
                ],
                name="unique_vendor_address_type",
            ),
        ]

    def __str__(self):
        return (
            f"{self.vendor} - "
            f"{self.get_address_type_display()}"
        )


class VendorVerificationDocument(models.Model):
    """
    Metadata for a private verification document.

    The actual document should eventually live in
    private object storage.

    storage_key points to that private object.
    """

    class DocumentType(models.TextChoices):
        OWNER_ID = (
            "OWNER_ID",
            "Owner / Representative ID",
        )

        COMPANY_REGISTRATION = (
            "COMPANY_REGISTRATION",
            "Company Registration Document",
        )

        PROOF_OF_ADDRESS = (
            "PROOF_OF_ADDRESS",
            "Proof of Address",
        )

        TAX_DOCUMENT = (
            "TAX_DOCUMENT",
            "Tax Document",
        )

        BANK_CONFIRMATION = (
            "BANK_CONFIRMATION",
            "Bank Confirmation",
        )

        OTHER = (
            "OTHER",
            "Other",
        )

    class Status(models.TextChoices):
        UPLOADED = (
            "UPLOADED",
            "Uploaded",
        )

        PENDING_REVIEW = (
            "PENDING_REVIEW",
            "Pending Review",
        )

        ACCEPTED = (
            "ACCEPTED",
            "Accepted",
        )

        REJECTED = (
            "REJECTED",
            "Rejected",
        )

        EXPIRED = (
            "EXPIRED",
            "Expired",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    application = models.ForeignKey(
        VendorOnboardingApplication,
        on_delete=models.CASCADE,
        related_name="documents",
    )

    document_type = models.CharField(
        max_length=40,
        choices=DocumentType.choices,
    )

    original_filename = models.CharField(
        max_length=255,
    )

    storage_key = models.CharField(
        max_length=500,
        unique=True,
    )

    quarantined_upload = models.OneToOneField(
    "uploads.QuarantinedUpload",
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name="vendor_verification_document",
    )

    mime_type = models.CharField(
        max_length=150,
        blank=True,
    )

    file_size_bytes = models.PositiveBigIntegerField(
        null=True,
        blank=True,
    )

    checksum_sha256 = models.CharField(
        max_length=64,
        blank=True,
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.UPLOADED,
    )

    is_current = models.BooleanField(
        default=True,
    )

    expiry_date = models.DateField(
        null=True,
        blank=True,
    )

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="vendor_verification_documents_uploaded",
    )

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="vendor_verification_documents_reviewed",
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    review_note = models.TextField(
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "vendor_onboarding_document"

        ordering = [
            "-created_at",
        ]

        indexes = [
            models.Index(
                fields=[
                    "application",
                    "document_type",
                    "is_current",
                ],
                name="vendor_doc_current_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.application.vendor} - "
            f"{self.get_document_type_display()}"
        )


class VendorVerificationReview(models.Model):
    """
    Immutable review/audit event for onboarding.
    """

    class Decision(models.TextChoices):
        REVIEW_STARTED = (
            "REVIEW_STARTED",
            "Review Started",
        )

        ACTION_REQUIRED = (
            "ACTION_REQUIRED",
            "Action Required",
        )

        APPROVED = (
            "APPROVED",
            "Approved",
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

    application = models.ForeignKey(
        VendorOnboardingApplication,
        on_delete=models.CASCADE,
        related_name="reviews",
    )

    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="vendor_verification_reviews",
    )

    decision = models.CharField(
        max_length=30,
        choices=Decision.choices,
    )

    note = models.TextField(
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "vendor_onboarding_review"

        ordering = [
            "-created_at",
        ]

    def __str__(self):
        return (
            f"{self.application.vendor} - "
            f"{self.decision}"
        )


class VendorPolicyAcceptance(models.Model):
    """
    Records exactly which version of a policy a
    vendor accepted and who accepted it.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.CASCADE,
        related_name="policy_acceptances",
    )

    accepted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="vendor_policy_acceptances",
    )

    policy_code = models.SlugField(
        max_length=100,
    )

    policy_version = models.CharField(
        max_length=50,
    )

    accepted_at = models.DateTimeField(
        default=timezone.now,
    )

    class Meta:
        db_table = "vendor_onboarding_policy_acceptance"

        ordering = [
            "-accepted_at",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "vendor",
                    "policy_code",
                    "policy_version",
                ],
                name="unique_vendor_policy_acceptance",
            ),
        ]

    def __str__(self):
        return (
            f"{self.vendor} - "
            f"{self.policy_code} "
            f"{self.policy_version}"
        )


class VendorPayoutProfile(models.Model):
    """
    Safe metadata about payout configuration.

    Do NOT store:
        full account number
        CVV
        card number
        payment credentials

    The payment/payout provider should hold those.
    """

    class Status(models.TextChoices):
        NOT_CONFIGURED = (
            "NOT_CONFIGURED",
            "Not Configured",
        )

        PENDING = (
            "PENDING",
            "Pending Verification",
        )

        VERIFIED = (
            "VERIFIED",
            "Verified",
        )

        RESTRICTED = (
            "RESTRICTED",
            "Restricted",
        )

        FAILED = (
            "FAILED",
            "Failed",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    vendor = models.OneToOneField(
        Vendor,
        on_delete=models.CASCADE,
        related_name="payout_profile",
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.NOT_CONFIGURED,
    )

    provider = models.CharField(
        max_length=100,
        blank=True,
    )

    provider_account_reference = models.CharField(
        max_length=255,
        blank=True,
    )

    bank_name = models.CharField(
        max_length=150,
        blank=True,
    )

    account_holder_name = models.CharField(
        max_length=255,
        blank=True,
    )

    account_last4 = models.CharField(
        max_length=4,
        blank=True,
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
        db_table = "vendor_onboarding_payout_profile"

    def __str__(self):
        return (
            f"{self.vendor} - "
            f"{self.status}"
        )