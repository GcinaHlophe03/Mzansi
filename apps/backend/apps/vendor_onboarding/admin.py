from django.contrib import admin

from .models import (
    VendorAddress,
    VendorOnboardingApplication,
    VendorPayoutProfile,
    VendorPolicyAcceptance,
    VendorVerificationDocument,
    VendorVerificationReview,
)


class VendorVerificationDocumentInline(
    admin.TabularInline
):
    model = VendorVerificationDocument

    extra = 0

    fields = (
        "document_type",
        "original_filename",
        "status",
        "is_current",
        "reviewed_at",
    )

    readonly_fields = (
        "reviewed_at",
    )


class VendorVerificationReviewInline(
    admin.TabularInline
):
    model = VendorVerificationReview

    extra = 0

    readonly_fields = (
        "reviewer",
        "decision",
        "note",
        "created_at",
    )

    can_delete = False


@admin.register(
    VendorOnboardingApplication
)
class VendorOnboardingApplicationAdmin(
    admin.ModelAdmin
):
    list_display = (
        "vendor",
        "status",
        "is_current",
        "submitted_at",
        "review_started_at",
        "completed_at",
    )

    list_filter = (
        "status",
        "is_current",
    )

    search_fields = (
        "vendor__legal_name",
        "vendor__trading_name",
    )

    readonly_fields = (
        "id",
        "submitted_at",
        "review_started_at",
        "completed_at",
        "created_at",
        "updated_at",
    )

    inlines = [
        VendorVerificationDocumentInline,
        VendorVerificationReviewInline,
    ]


@admin.register(VendorAddress)
class VendorAddressAdmin(
    admin.ModelAdmin
):
    list_display = (
        "vendor",
        "address_type",
        "city",
        "province",
        "country",
    )

    list_filter = (
        "address_type",
        "country",
        "province",
    )

    search_fields = (
        "vendor__legal_name",
        "city",
        "postal_code",
    )


@admin.register(VendorVerificationDocument)
class VendorVerificationDocumentAdmin(
    admin.ModelAdmin
):
    list_display = (
        "application",
        "document_type",
        "status",
        "is_current",
        "reviewed_at",
    )

    list_filter = (
        "document_type",
        "status",
        "is_current",
    )

    search_fields = (
        "application__vendor__legal_name",
        "original_filename",
    )

    readonly_fields = (
        "id",
        "storage_key",
        "checksum_sha256",
        "created_at",
        "updated_at",
    )


@admin.register(VendorVerificationReview)
class VendorVerificationReviewAdmin(
    admin.ModelAdmin
):
    list_display = (
        "application",
        "reviewer",
        "decision",
        "created_at",
    )

    list_filter = (
        "decision",
    )

    readonly_fields = (
        "id",
        "created_at",
    )


@admin.register(VendorPolicyAcceptance)
class VendorPolicyAcceptanceAdmin(
    admin.ModelAdmin
):
    list_display = (
        "vendor",
        "policy_code",
        "policy_version",
        "accepted_by",
        "accepted_at",
    )

    search_fields = (
        "vendor__legal_name",
        "policy_code",
    )


@admin.register(VendorPayoutProfile)
class VendorPayoutProfileAdmin(
    admin.ModelAdmin
):
    list_display = (
        "vendor",
        "status",
        "provider",
        "bank_name",
        "account_last4",
        "verified_at",
    )

    list_filter = (
        "status",
        "provider",
    )

    search_fields = (
        "vendor__legal_name",
        "provider_account_reference",
    )

    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
    )