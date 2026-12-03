from celery import shared_task
from django.db import transaction

from apps.quotes.models import (
    QuoteRequestAttachment,
)
from apps.uploads.models import (
    QuarantinedUpload,
)
from apps.common.files.storage import (
    private_storage,
    quarantine_storage,
)



@shared_task(
    name=(
        "apps.quotes.tasks."
        "finalize_quote_attachment_scan"
    )
)
def finalize_quote_attachment_scan(
    attachment_id,
    upload_id,
):
    """
    Finalize a quote attachment after scanning.

    upload_id is supplied separately so storage can
    still be cleaned if the attachment was deleted
    while a scanner was already processing it.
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
                "attachment_id": str(
                    attachment_id
                ),
                "status": "UPLOAD_MISSING",
            }

        try:
            attachment = (
                QuoteRequestAttachment.objects
                .select_for_update()
                .get(
                    pk=attachment_id
                )
            )

        except QuoteRequestAttachment.DoesNotExist:
            cleanup_keys = (
                upload.quarantine_key,
                upload.destination_key,
            )

        else:
            if (
                attachment.quarantined_upload_id
                != upload.id
            ):
                return {
                    "attachment_id": str(
                        attachment.id
                    ),
                    "status": "STALE",
                }

            if (
                upload.status
                == QuarantinedUpload.Status.CLEAN
            ):
                if not attachment.file:
                    attachment.file = (
                        upload.destination_key
                    )

                    attachment.save(
                        update_fields=[
                            "file",
                        ]
                    )

                return {
                    "attachment_id": str(
                        attachment.id
                    ),
                    "status": "CLEAN",
                }

            if (
                upload.status
                == QuarantinedUpload.Status.INFECTED
            ):
                return {
                    "attachment_id": str(
                        attachment.id
                    ),
                    "status": "INFECTED",
                }

            return {
                "attachment_id": str(
                    attachment.id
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
        "attachment_id": str(
            attachment_id
        ),
        "status": "DELETED",
    }