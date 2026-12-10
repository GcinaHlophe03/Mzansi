from django.db import transaction
from django.utils import timezone

from apps.moderation.models import (
    ModerationAction,
    ModerationCase,
    Report,
)
from apps.offerings.models import Offering
from apps.reviews.models import Review
from apps.reviews.services.review_service import (
    rebuild_rating_summary,
)
from apps.stores.models import Store
from apps.vendors.models import Vendor


@transaction.atomic
def open_moderation_case(
    *,
    report,
    assigned_to=None,
):
    report.status = (
        Report.Status.UNDER_REVIEW
    )

    report.save(
        update_fields=["status"]
    )

    case, _ = (
        ModerationCase.objects
        .get_or_create(
            report=report,
            defaults={
                "assigned_to": assigned_to,
                "status": (
                    ModerationCase
                    .Status
                    .INVESTIGATING
                ),
            },
        )
    )

    return case


@transaction.atomic
def apply_moderation_action(
    *,
    case,
    actor,
    action_type,
    reason="",
):
    report = case.report

    if action_type == ModerationAction.ActionType.HIDE_STORE:
        if report.target_type != Report.TargetType.STORE:
            raise ValueError("Report target is not a store.")
        changed = Store.objects.filter(pk=report.target_id, status=Store.Status.ACTIVE).update(
            status=Store.Status.PAUSED, updated_at=timezone.now(),
        )
        if not changed:
            raise ValueError("The listing is already unavailable. Resolve the report with a note.")

    elif action_type == (
        ModerationAction
        .ActionType
        .HIDE_OFFERING
    ):
        if report.target_type != (
            Report.TargetType.OFFERING
        ):
            raise ValueError(
                "Report target is not an Offering."
            )

        offering = Offering.objects.get(
            pk=report.target_id
        )

        offering.status = (
            Offering.Status.PAUSED
        )

        offering.moderation_status = (
            Offering
            .ModerationStatus
            .FLAGGED
        )

        offering.save()

    elif action_type == (
        ModerationAction
        .ActionType
        .HIDE_REVIEW
    ):
        review = Review.objects.get(
            pk=report.target_id
        )

        review.status = Review.Status.HIDDEN
        review.save(
            update_fields=[
                "status",
                "updated_at",
            ]
        )

        if review.offering_id:
            rebuild_rating_summary(offering=review.offering)

    elif action_type == (
        ModerationAction
        .ActionType
        .SUSPEND_VENDOR
    ):
        vendor = Vendor.objects.get(
            pk=report.target_id
        )

        vendor.status = (
            Vendor.Status.SUSPENDED
        )

        vendor.save(
            update_fields=[
                "status",
                "updated_at",
            ]
        )

    action = ModerationAction.objects.create(
        case=case,
        actor=actor,
        action_type=action_type,
        reason=reason,
    )

    return action