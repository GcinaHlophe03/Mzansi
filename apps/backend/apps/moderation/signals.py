from django.db.models.deletion import (
    ProtectedError,
)
from django.db.models.signals import (
    post_delete,
    pre_delete,
)
from django.dispatch import receiver

from apps.common.files.lifecycle import (
    delete_file_after_commit,
)
from apps.moderation.models import (
    DisputeEvidence,
    ReportEvidence,
)


def _protect_legal_hold(
    instance,
):
    if instance.legal_hold:
        raise ProtectedError(
            (
                "Evidence under legal hold "
                "cannot be deleted."
            ),
            {
                instance,
            },
        )


@receiver(
    pre_delete,
    sender=ReportEvidence,
)
def protect_report_evidence_hold(
    sender,
    instance,
    **kwargs,
):
    _protect_legal_hold(
        instance
    )


@receiver(
    pre_delete,
    sender=DisputeEvidence,
)
def protect_dispute_evidence_hold(
    sender,
    instance,
    **kwargs,
):
    _protect_legal_hold(
        instance
    )


@receiver(
    post_delete,
    sender=ReportEvidence,
)
def cleanup_report_evidence(
    sender,
    instance,
    **kwargs,
):
    delete_file_after_commit(
        file=instance.file
    )


@receiver(
    post_delete,
    sender=DisputeEvidence,
)
def cleanup_dispute_evidence(
    sender,
    instance,
    **kwargs,
):
    delete_file_after_commit(
        file=instance.file
    )