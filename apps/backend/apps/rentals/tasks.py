from celery import shared_task

from django.utils import timezone
from django.db import transaction

from apps.rentals.models import (
    RentalConditionEvidence,
)
from apps.uploads.models import (
    QuarantinedUpload,
)
from apps.common.files.storage import (
    private_storage,
    quarantine_storage,
)
from apps.rentals.models import (
    RentalHold,
)
from apps.rentals.services.rental_service import (
    expire_rental_hold,
)


@shared_task(
    name=(
        "apps.rentals.tasks."
        "finalize_rental_evidence_scan"
    )
)
def finalize_rental_evidence_scan(
    evidence_id,
    upload_id,
):
    """
    Finalize rental evidence after scanning.

    The separate upload_id allows cleanup after a
    delete-while-scanning race.
    """

    cleanup_keys = None

    with transaction.atomic():
        try:
            upload = (
                QuarantinedUpload.objects
                .get(
                    pk=upload_id
                )
            )
        except QuarantinedUpload.DoesNotExist:
            return {
                "evidence_id": str(
                    evidence_id
                ),
                "status": "UPLOAD_MISSING",
            }

        try:
            evidence = (
                RentalConditionEvidence.objects
                .select_for_update()
                .get(
                    pk=evidence_id
                )
            )

        except RentalConditionEvidence.DoesNotExist:
            cleanup_keys = (
                upload.quarantine_key,
                upload.destination_key,
            )

        else:
            if (
                evidence.quarantined_upload_id
                != upload.id
            ):
                return {
                    "evidence_id": str(
                        evidence.id
                    ),
                    "status": "STALE",
                }

            if (
                upload.status
                == QuarantinedUpload.Status.CLEAN
            ):
                if not evidence.file:
                    evidence.file = (
                        upload.destination_key
                    )

                    evidence.save(
                        update_fields=[
                            "file",
                        ]
                    )

                return {
                    "evidence_id": str(
                        evidence.id
                    ),
                    "status": "CLEAN",
                }

            if (
                upload.status
                == QuarantinedUpload.Status.INFECTED
            ):
                return {
                    "evidence_id": str(
                        evidence.id
                    ),
                    "status": "INFECTED",
                }

            return {
                "evidence_id": str(
                    evidence.id
                ),
                "status": "WAITING",
            }

    if cleanup_keys is not None:
        try:
            quarantine_storage().delete(
                cleanup_keys[0]
            )
        except Exception:
            pass

        try:
            private_storage().delete(
                cleanup_keys[1]
            )
        except Exception:
            pass

    return {
        "evidence_id": str(
            evidence_id
        ),
        "status": "DELETED",
    }