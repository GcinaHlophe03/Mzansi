import logging

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.moderation.models import (
    Dispute,
    DisputeEvidence,
    ModerationCase,
    Report,
    ReportEvidence,
)


logger = logging.getLogger(__name__)


REPORT_TERMINAL_STATUSES = {
    Report.Status.RESOLVED,
    Report.Status.DISMISSED,
}


CASE_TERMINAL_STATUSES = {
    ModerationCase.Status.RESOLVED,
    ModerationCase.Status.CLOSED,
}


DISPUTE_TERMINAL_STATUSES = {
    Dispute.Status.RESOLVED_CUSTOMER,
    Dispute.Status.RESOLVED_VENDOR,
    Dispute.Status.CLOSED,
}


def _delete_batch(
    *,
    queryset,
    batch_size,
):
    """
    Delete one locked batch.

    Only the evidence rows themselves are locked.

    This is important because the report query may contain
    an OUTER JOIN to ModerationCase. PostgreSQL does not
    allow FOR UPDATE to lock the nullable side of an outer
    join.

    post_delete signals handle object-storage deletion
    after the database transaction commits.
    """

    with transaction.atomic():
        records = list(
            queryset
            .select_for_update(
                skip_locked=True,
                of=("self",),
            )
            .order_by(
                "retention_until",
                "created_at",
            )[:batch_size]
        )

        for record in records:
            record.delete()

        return len(records)


def _purge_queryset(
    *,
    queryset,
    batch_size,
    max_batches,
):
    deleted = 0

    for _ in range(
        max_batches
    ):
        count = _delete_batch(
            queryset=queryset,
            batch_size=batch_size,
        )

        deleted += count

        if count < batch_size:
            break

    return deleted


def purge_expired_moderation_evidence(
    *,
    now=None,
    batch_size=200,
    max_batches=10,
    dry_run=False,
):
    """
    Purge moderation/dispute evidence only when:

    - retention_until has elapsed
    - legal_hold is False
    - the parent workflow is terminal

    Report evidence is additionally protected while an
    associated ModerationCase remains open/investigating.
    """

    now = (
        now
        or timezone.now()
    )

    report_queryset = (
        ReportEvidence.objects
        .filter(
            retention_until__isnull=False,
            retention_until__lte=now,
            legal_hold=False,
            report__status__in=(
                REPORT_TERMINAL_STATUSES
            ),
        )
        .filter(
            Q(
                report__case__isnull=True
            )
            |
            Q(
                report__case__status__in=(
                    CASE_TERMINAL_STATUSES
                )
            )
        )
    )

    dispute_queryset = (
        DisputeEvidence.objects
        .filter(
            retention_until__isnull=False,
            retention_until__lte=now,
            legal_hold=False,
            dispute__status__in=(
                DISPUTE_TERMINAL_STATUSES
            ),
        )
    )

    if dry_run:
        return {
            "dry_run": True,
            "report_evidence": (
                report_queryset.count()
            ),
            "dispute_evidence": (
                dispute_queryset.count()
            ),
        }

    report_deleted = (
        _purge_queryset(
            queryset=report_queryset,
            batch_size=batch_size,
            max_batches=max_batches,
        )
    )

    dispute_deleted = (
        _purge_queryset(
            queryset=dispute_queryset,
            batch_size=batch_size,
            max_batches=max_batches,
        )
    )

    result = {
        "dry_run": False,
        "report_evidence": (
            report_deleted
        ),
        "dispute_evidence": (
            dispute_deleted
        ),
        "total": (
            report_deleted
            + dispute_deleted
        ),
    }

    logger.info(
        (
            "Moderation evidence retention "
            "cleanup complete: %s"
        ),
        result,
    )

    return result