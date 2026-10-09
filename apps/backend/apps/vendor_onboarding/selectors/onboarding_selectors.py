from apps.vendor_onboarding.constants import (
    REQUIRED_VENDOR_POLICIES,
)
from apps.vendor_onboarding.models import (
    VendorAddress,
    VendorOnboardingApplication,
    VendorPayoutProfile,
    VendorPolicyAcceptance,
    VendorVerificationDocument,
)
from apps.vendors.models import Vendor


def get_current_onboarding_application(
    vendor,
):
    return (
        VendorOnboardingApplication.objects
        .filter(
            vendor=vendor,
            is_current=True,
        )
        .first()
    )


def get_required_document_types(
    vendor,
):
    required = [
        VendorVerificationDocument
        .DocumentType
        .OWNER_ID,

        VendorVerificationDocument
        .DocumentType
        .PROOF_OF_ADDRESS,
    ]

    company_types = {
        Vendor.BusinessType.PRIVATE_COMPANY,
        Vendor.BusinessType.CLOSE_CORPORATION,
        Vendor.BusinessType.NON_PROFIT,
    }

    if vendor.business_type in company_types:
        required.append(
            VendorVerificationDocument
            .DocumentType
            .COMPANY_REGISTRATION
        )

    return required


def get_onboarding_checklist(
    *,
    application,
):
    vendor = application.vendor

    missing_items = []

    # ---------------------------------
    # Business address
    # ---------------------------------

    registered_address_exists = (
        VendorAddress.objects
        .filter(
            vendor=vendor,
            address_type=(
                VendorAddress
                .AddressType
                .REGISTERED
            ),
        )
        .exists()
    )

    if not registered_address_exists:
        missing_items.append(
            "registered_address"
        )

    # ---------------------------------
    # Verification documents
    # ---------------------------------

    required_documents = (
        get_required_document_types(
            vendor
        )
    )

    for document_type in required_documents:
        document_exists = (
            VendorVerificationDocument.objects
            .filter(
                application=application,
                document_type=document_type,
                is_current=True,
            )
            .exclude(
                status=(
                    VendorVerificationDocument
                    .Status
                    .REJECTED
                ),
            )
            .exists()
        )

        if not document_exists:
            missing_items.append(
                f"document:{document_type}"
            )

    # ---------------------------------
    # Required policies
    # ---------------------------------

    accepted_policy_codes = set(
        VendorPolicyAcceptance.objects
        .filter(
            vendor=vendor,
            policy_code__in=(
                REQUIRED_VENDOR_POLICIES
            ),
        )
        .values_list(
            "policy_code",
            flat=True,
        )
    )

    for policy_code in REQUIRED_VENDOR_POLICIES:
        if (
            policy_code
            not in accepted_policy_codes
        ):
            missing_items.append(
                f"policy:{policy_code}"
            )

    # ---------------------------------
    # Payout configuration
    # ---------------------------------

    payout_profile = (
        VendorPayoutProfile.objects
        .filter(
            vendor=vendor,
        )
        .first()
    )

    payout_ready = bool(
        payout_profile
        and payout_profile.status
        in {
            VendorPayoutProfile.Status.PENDING,
            VendorPayoutProfile.Status.VERIFIED,
        }
    )

    if not payout_ready:
        missing_items.append(
            "payout_profile"
        )

    return {
        "is_complete": (
            len(missing_items) == 0
        ),
        "missing_items": missing_items,
    }