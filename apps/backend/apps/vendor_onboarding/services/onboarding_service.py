from django.db import transaction
from django.utils import timezone

from apps.vendor_onboarding.exceptions import (
    InvalidOnboardingTransition,
    OnboardingNotReady,
    VendorOnboardingPermissionDenied,
)
from apps.vendor_onboarding.models import (
    VendorOnboardingApplication,
    VendorVerificationReview,
)
from apps.vendor_onboarding.selectors.onboarding_selectors import (
    get_current_onboarding_application,
    get_onboarding_checklist,
)
from apps.vendors.models import (
    Vendor,
    VendorMembership,
)
from apps.vendors.selectors.vendor_selectors import (
    user_has_vendor_role,
)


def _require_onboarding_manager(
    *,
    user,
    vendor,
):
    allowed = user_has_vendor_role(
        user=user,
        vendor=vendor,
        roles=[
            VendorMembership.Role.OWNER,
            VendorMembership.Role.ADMIN,
        ],
    )

    if not allowed:
        raise VendorOnboardingPermissionDenied(
            "Only a vendor Owner or Administrator "
            "can manage onboarding."
        )


@transaction.atomic
def start_onboarding(
    *,
    vendor,
    user,
):
    _require_onboarding_manager(
        user=user,
        vendor=vendor,
    )

    vendor = (
        Vendor.objects
        .select_for_update()
        .get(
            pk=vendor.pk,
        )
    )

    current = (
        get_current_onboarding_application(
            vendor
        )
    )

    if current:
        return current

    return (
        VendorOnboardingApplication.objects
        .create(
            vendor=vendor,
            created_by=user,
        )
    )


@transaction.atomic
def submit_onboarding(
    *,
    application,
    user,
):
    application = (
        VendorOnboardingApplication.objects
        .select_for_update()
        .select_related("vendor")
        .get(
            pk=application.pk,
        )
    )

    _require_onboarding_manager(
        user=user,
        vendor=application.vendor,
    )

    if application.status not in {
        VendorOnboardingApplication.Status.DRAFT,
        VendorOnboardingApplication
        .Status
        .ACTION_REQUIRED,
    }:
        raise InvalidOnboardingTransition(
            "This onboarding application cannot "
            "currently be submitted."
        )

    checklist = get_onboarding_checklist(
        application=application,
    )

    if not checklist["is_complete"]:
        raise OnboardingNotReady(
            missing_items=(
                checklist[
                    "missing_items"
                ]
            ),
        )

    application.status = (
        VendorOnboardingApplication
        .Status
        .SUBMITTED
    )

    application.submitted_at = (
        timezone.now()
    )

    application.save(
        update_fields=[
            "status",
            "submitted_at",
            "updated_at",
        ]
    )

    vendor = application.vendor

    vendor.verification_status = (
        Vendor.VerificationStatus.PENDING
    )

    vendor.save(
        update_fields=[
            "verification_status",
            "updated_at",
        ]
    )

    return application


@transaction.atomic
def begin_review(
    *,
    application,
    reviewer,
):
    application = (
        VendorOnboardingApplication.objects
        .select_for_update()
        .select_related("vendor")
        .get(
            pk=application.pk,
        )
    )

    if application.status != (
        VendorOnboardingApplication
        .Status
        .SUBMITTED
    ):
        raise InvalidOnboardingTransition(
            "Only submitted applications may "
            "enter review."
        )

    application.status = (
        VendorOnboardingApplication
        .Status
        .UNDER_REVIEW
    )

    application.review_started_at = (
        timezone.now()
    )

    application.save(
        update_fields=[
            "status",
            "review_started_at",
            "updated_at",
        ]
    )

    VendorVerificationReview.objects.create(
        application=application,
        reviewer=reviewer,
        decision=(
            VendorVerificationReview
            .Decision
            .REVIEW_STARTED
        ),
    )

    return application


@transaction.atomic
def request_onboarding_changes(
    *,
    application,
    reviewer,
    note,
):
    application = (
        VendorOnboardingApplication.objects
        .select_for_update()
        .get(
            pk=application.pk,
        )
    )

    if application.status != (
        VendorOnboardingApplication
        .Status
        .UNDER_REVIEW
    ):
        raise InvalidOnboardingTransition(
            "Changes can only be requested from "
            "an application under review."
        )

    application.status = (
        VendorOnboardingApplication
        .Status
        .ACTION_REQUIRED
    )

    application.save(
        update_fields=[
            "status",
            "updated_at",
        ]
    )

    VendorVerificationReview.objects.create(
        application=application,
        reviewer=reviewer,
        decision=(
            VendorVerificationReview
            .Decision
            .ACTION_REQUIRED
        ),
        note=note,
    )

    return application


@transaction.atomic
def approve_onboarding(
    *,
    application,
    reviewer,
    note="",
):
    application = (
        VendorOnboardingApplication.objects
        .select_for_update()
        .select_related("vendor")
        .get(
            pk=application.pk,
        )
    )

    if application.status != (
        VendorOnboardingApplication
        .Status
        .UNDER_REVIEW
    ):
        raise InvalidOnboardingTransition(
            "Only an application under review "
            "may be approved."
        )

    now = timezone.now()

    application.status = (
        VendorOnboardingApplication
        .Status
        .APPROVED
    )

    application.completed_at = now

    application.save(
        update_fields=[
            "status",
            "completed_at",
            "updated_at",
        ]
    )

    vendor = application.vendor

    vendor.verification_status = (
        Vendor.VerificationStatus.VERIFIED
    )

    vendor.status = (
        Vendor.Status.ACTIVE
    )

    vendor.verified_at = now

    vendor.save(
        update_fields=[
            "verification_status",
            "status",
            "verified_at",
            "updated_at",
        ]
    )

    VendorVerificationReview.objects.create(
        application=application,
        reviewer=reviewer,
        decision=(
            VendorVerificationReview
            .Decision
            .APPROVED
        ),
        note=note,
    )

    return application


@transaction.atomic
def reject_onboarding(
    *,
    application,
    reviewer,
    note,
):
    application = (
        VendorOnboardingApplication.objects
        .select_for_update()
        .select_related("vendor")
        .get(
            pk=application.pk,
        )
    )

    if application.status != (
        VendorOnboardingApplication
        .Status
        .UNDER_REVIEW
    ):
        raise InvalidOnboardingTransition(
            "Only an application under review "
            "may be rejected."
        )

    now = timezone.now()

    application.status = (
        VendorOnboardingApplication
        .Status
        .REJECTED
    )

    application.completed_at = now

    application.save(
        update_fields=[
            "status",
            "completed_at",
            "updated_at",
        ]
    )

    vendor = application.vendor

    vendor.verification_status = (
        Vendor.VerificationStatus.REJECTED
    )

    vendor.status = (
        Vendor.Status.RESTRICTED
    )

    vendor.save(
        update_fields=[
            "verification_status",
            "status",
            "updated_at",
        ]
    )

    VendorVerificationReview.objects.create(
        application=application,
        reviewer=reviewer,
        decision=(
            VendorVerificationReview
            .Decision
            .REJECTED
        ),
        note=note,
    )

    return application