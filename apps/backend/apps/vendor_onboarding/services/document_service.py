from django.db import transaction
from django.utils import timezone

from apps.vendor_onboarding.models import (
    VendorVerificationDocument,
)


@transaction.atomic
def register_verification_document(
    *,
    application,
    document_type,
    original_filename,
    storage_key,
    uploaded_by,
    mime_type="",
    file_size_bytes=None,
    checksum_sha256="",
    expiry_date=None,
):
    """
    Register metadata for a verification file that
    has already been securely stored.

    Replaces the previous current document of the
    same type.
    """

    (
        VendorVerificationDocument.objects
        .filter(
            application=application,
            document_type=document_type,
            is_current=True,
        )
        .update(
            is_current=False,
        )
    )

    return (
        VendorVerificationDocument.objects
        .create(
            application=application,
            document_type=document_type,
            original_filename=(
                original_filename
            ),
            storage_key=storage_key,
            mime_type=mime_type,
            file_size_bytes=(
                file_size_bytes
            ),
            checksum_sha256=(
                checksum_sha256
            ),
            expiry_date=expiry_date,
            uploaded_by=uploaded_by,
            status=(
                VendorVerificationDocument
                .Status
                .PENDING_REVIEW
            ),
            is_current=True,
        )
    )


def accept_document(
    *,
    document,
    reviewer,
    note="",
):
    document.status = (
        VendorVerificationDocument
        .Status
        .ACCEPTED
    )

    document.reviewed_by = reviewer

    document.reviewed_at = timezone.now()

    document.review_note = note

    document.save(
        update_fields=[
            "status",
            "reviewed_by",
            "reviewed_at",
            "review_note",
            "updated_at",
        ]
    )


def reject_document(
    *,
    document,
    reviewer,
    note,
):
    document.status = (
        VendorVerificationDocument
        .Status
        .REJECTED
    )

    document.reviewed_by = reviewer

    document.reviewed_at = timezone.now()

    document.review_note = note

    document.save(
        update_fields=[
            "status",
            "reviewed_by",
            "reviewed_at",
            "review_note",
            "updated_at",
        ]
    )