from django.test import TestCase

from apps.accounts.models import User
from apps.vendor_onboarding.constants import (
    REQUIRED_VENDOR_POLICIES,
)
from apps.vendor_onboarding.exceptions import (
    OnboardingNotReady,
)
from apps.vendor_onboarding.models import (
    VendorAddress,
    VendorOnboardingApplication,
    VendorPayoutProfile,
    VendorPolicyAcceptance,
    VendorVerificationDocument,
)
from apps.vendor_onboarding.services.document_service import (
    register_verification_document,
)
from apps.vendor_onboarding.services.onboarding_service import (
    approve_onboarding,
    begin_review,
    start_onboarding,
    submit_onboarding,
)
from apps.vendors.models import Vendor
from apps.vendors.services.vendor_service import (
    create_vendor,
)


class VendorOnboardingTests(TestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner@mzansi.co.za",
            password="Password123!",
        )

        self.reviewer = User.objects.create_superuser(
            email="reviewer@mzansi.co.za",
            password="Password123!",
        )

        self.vendor = create_vendor(
            owner=self.owner,
            legal_name="Test Business",
            business_type=(
                Vendor.BusinessType
                .SOLE_PROPRIETOR
            ),
        )

        self.application = (
            start_onboarding(
                vendor=self.vendor,
                user=self.owner,
            )
        )

    def test_onboarding_starts_as_draft(
        self,
    ):
        self.assertEqual(
            self.application.status,
            VendorOnboardingApplication
            .Status
            .DRAFT,
        )

    def test_incomplete_application_cannot_submit(
        self,
    ):
        with self.assertRaises(
            OnboardingNotReady
        ):
            submit_onboarding(
                application=self.application,
                user=self.owner,
            )

    def complete_application(self):
        VendorAddress.objects.create(
            vendor=self.vendor,
            address_type=(
                VendorAddress
                .AddressType
                .REGISTERED
            ),
            recipient_or_business_name=(
                "Test Business"
            ),
            address_line_1=(
                "10 Marketplace Road"
            ),
            city="Durban",
            province="KwaZulu-Natal",
            postal_code="4001",
        )

        register_verification_document(
            application=self.application,
            document_type=(
                VendorVerificationDocument
                .DocumentType
                .OWNER_ID
            ),
            original_filename="id.pdf",
            storage_key=(
                "private/test/id.pdf"
            ),
            uploaded_by=self.owner,
        )

        register_verification_document(
            application=self.application,
            document_type=(
                VendorVerificationDocument
                .DocumentType
                .PROOF_OF_ADDRESS
            ),
            original_filename=(
                "proof-address.pdf"
            ),
            storage_key=(
                "private/test/"
                "proof-address.pdf"
            ),
            uploaded_by=self.owner,
        )

        for policy_code in (
            REQUIRED_VENDOR_POLICIES
        ):
            (
                VendorPolicyAcceptance
                .objects
                .create(
                    vendor=self.vendor,
                    accepted_by=self.owner,
                    policy_code=(
                        policy_code
                    ),
                    policy_version="1.0",
                )
            )

        VendorPayoutProfile.objects.create(
            vendor=self.vendor,
            status=(
                VendorPayoutProfile
                .Status
                .PENDING
            ),
            provider="TEST_PROVIDER",
            provider_account_reference=(
                "test_vendor_123"
            ),
            bank_name="Test Bank",
            account_last4="1234",
        )

    def test_complete_application_can_submit(
        self,
    ):
        self.complete_application()

        submit_onboarding(
            application=self.application,
            user=self.owner,
        )

        self.application.refresh_from_db()

        self.vendor.refresh_from_db()

        self.assertEqual(
            self.application.status,
            VendorOnboardingApplication
            .Status
            .SUBMITTED,
        )

        self.assertEqual(
            self.vendor.verification_status,
            Vendor.VerificationStatus.PENDING,
        )

    def test_approved_application_verifies_vendor(
        self,
    ):
        self.complete_application()

        submit_onboarding(
            application=self.application,
            user=self.owner,
        )

        begin_review(
            application=self.application,
            reviewer=self.reviewer,
        )

        approve_onboarding(
            application=self.application,
            reviewer=self.reviewer,
        )

        self.application.refresh_from_db()

        self.vendor.refresh_from_db()

        self.assertEqual(
            self.application.status,
            VendorOnboardingApplication
            .Status
            .APPROVED,
        )

        self.assertEqual(
            self.vendor.verification_status,
            Vendor.VerificationStatus
            .VERIFIED,
        )

        self.assertEqual(
            self.vendor.status,
            Vendor.Status.ACTIVE,
        )