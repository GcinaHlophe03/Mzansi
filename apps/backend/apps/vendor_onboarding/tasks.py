from celery import shared_task
from django.db import transaction

from apps.uploads.models import QuarantinedUpload
from apps.vendor_onboarding.models import (
    VendorOnboardingApplication,
    VendorVerificationDocument,
)


@shared_task(
    name=(
        "apps.vendor_onboarding.tasks."
        "finalize_verification_document_scan"
    ),
)
def finalize_verification_document_scan(
    upload_id,
):
    """
    Apply the terminal malware-scan result to the
    corresponding vendor verification document.

    CLEAN:
        UPLOADED -> PENDING_REVIEW
        new document becomes current
        previous document of the same type stops
        being current

    INFECTED:
        UPLOADED -> REJECTED
        document never becomes current

    Other scan states:
        make no domain transition
    """

    with transaction.atomic():
        try:
            document = (
                VendorVerificationDocument.objects
                .select_for_update()
                .select_related(
                    "quarantined_upload",
                )
                .get(
                    quarantined_upload_id=upload_id,
                )
            )
        except (
            VendorVerificationDocument.DoesNotExist
        ):
            return {
                "upload_id": str(upload_id),
                "status": "DOCUMENT_NOT_FOUND",
            }

        upload = document.quarantined_upload

        # Serialize KYC replacement finalization for
        # this onboarding application.
        (
            VendorOnboardingApplication.objects
            .select_for_update()
            .get(
                pk=document.application_id,
            )
        )

        if (
            upload.status
            == QuarantinedUpload.Status.CLEAN
        ):
            # Idempotency: never downgrade a document
            # that has already moved past UPLOADED.
            if (
                document.status
                != VendorVerificationDocument
                .Status
                .UPLOADED
            ):
                return {
                    "upload_id": str(upload_id),
                    "status": document.status,
                }

            (
                VendorVerificationDocument.objects
                .filter(
                    application_id=(
                        document.application_id
                    ),
                    document_type=(
                        document.document_type
                    ),
                    is_current=True,
                )
                .exclude(
                    pk=document.pk,
                )
                .update(
                    is_current=False,
                )
            )

            document.status = (
                VendorVerificationDocument
                .Status
                .PENDING_REVIEW
            )

            document.is_current = True

            document.save(
                update_fields=[
                    "status",
                    "is_current",
                    "updated_at",
                ]
            )

            return {
                "upload_id": str(upload_id),
                "status": document.status,
            }

        if (
            upload.status
            == QuarantinedUpload.Status.INFECTED
        ):
            if (
                document.status
                == VendorVerificationDocument
                .Status
                .UPLOADED
            ):
                document.status = (
                    VendorVerificationDocument
                    .Status
                    .REJECTED
                )

                document.is_current = False

                document.save(
                    update_fields=[
                        "status",
                        "is_current",
                        "updated_at",
                    ]
                )

            return {
                "upload_id": str(upload_id),
                "status": document.status,
            }

        return {
            "upload_id": str(upload_id),
            "status": "WAITING",
            "scan_status": upload.status,
        }