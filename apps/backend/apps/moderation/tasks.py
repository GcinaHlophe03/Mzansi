from celery import shared_task

from celery import shared_task
from django.db import transaction

from apps.uploads.models import (
    QuarantinedUpload,
)
from apps.moderation.models import (
    DisputeEvidence,
    ReportEvidence,
)

from apps.moderation.services.retention_service import (
    purge_expired_moderation_evidence
    as purge_expired_evidence_service,
)


@shared_task(
    name=(
        "apps.moderation.tasks."
        "finalize_moderation_evidence_scan"
    )
)
def finalize_moderation_evidence_scan(
    upload_id,
):
    with transaction.atomic():
        try:
            upload = (
                QuarantinedUpload.objects
                .select_for_update()
                .get(
                    pk=upload_id
                )
            )
        except QuarantinedUpload.DoesNotExist:
            return {
                "upload_id": upload_id,
                "status": "UPLOAD_NOT_FOUND",
            }

        evidence = (
            ReportEvidence.objects
            .select_for_update()
            .filter(
                quarantined_upload_id=upload_id
            )
            .first()
        )

        evidence_type = "REPORT"

        if evidence is None:
            evidence = (
                DisputeEvidence.objects
                .select_for_update()
                .filter(
                    quarantined_upload_id=(
                        upload_id
                    )
                )
                .first()
            )

            evidence_type = "DISPUTE"

        if evidence is None:
            return {
                "upload_id": upload_id,
                "status": "EVIDENCE_NOT_FOUND",
            }

        if (
            upload.status
            == QuarantinedUpload.Status.CLEAN
        ):
            if (
                evidence.file
                and evidence.file.name
                == upload.destination_key
            ):
                return {
                    "upload_id": upload_id,
                    "status": "CLEAN",
                    "evidence_type": evidence_type,
                }

            evidence.file = (
                upload.destination_key
            )

            evidence.save(
                update_fields=[
                    "file",
                ]
            )

            return {
                "upload_id": upload_id,
                "status": "CLEAN",
                "evidence_type": evidence_type,
            }

        if (
            upload.status
            == QuarantinedUpload.Status.INFECTED
        ):
            if evidence.file:
                evidence.file = None

                evidence.save(
                    update_fields=[
                        "file",
                    ]
                )

            return {
                "upload_id": upload_id,
                "status": "INFECTED",
                "evidence_type": evidence_type,
            }

        return {
            "upload_id": upload_id,
            "status": "WAITING",
            "scan_status": upload.status,
            "evidence_type": evidence_type,
        }