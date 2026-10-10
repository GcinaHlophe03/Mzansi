import hashlib
from pathlib import Path

from django.core.files.storage import (
    storages,
)
from django.db import transaction
from django.utils import timezone

from apps.common.files.paths import (
    private_file_upload_path,
)
from apps.common.files.validators import (
    validate_private_document,
)
from apps.vendor_onboarding.exceptions import (
    VendorOnboardingPermissionDenied,
)
from apps.vendor_onboarding.models import (
    VendorOnboardingApplication,
    VendorVerificationDocument,
)
from apps.vendors.models import (
    VendorMembership,
)
from apps.vendors.selectors.vendor_selectors import (
    user_has_vendor_role,
)


DOCUMENT_MANAGEMENT_ROLES = (
    VendorMembership.Role.OWNER,
    VendorMembership.Role.ADMIN,
)


DOCUMENT_UPLOAD_STATUSES = {
    VendorOnboardingApplication.Status.DRAFT,
    VendorOnboardingApplication.Status.ACTION_REQUIRED,
}


def _require_document_manager(
    *,
    user,
    vendor,
):
    allowed = user_has_vendor_role(
        user=user,
        vendor=vendor,
        roles=DOCUMENT_MANAGEMENT_ROLES,
    )

    if not allowed:
        raise VendorOnboardingPermissionDenied(
            (
                "Only a vendor Owner or "
                "Administrator can manage "
                "verification documents."
            )
        )


def _safe_original_filename(
    filename,
):
    """
    Keep only the final filename component.

    A browser-supplied path must never become part
    of stored metadata or an object-storage key.
    """

    filename = (
        Path(filename or "document")
        .name
    )

    return filename[:255]


def _file_sha256(
    file,
):
    """
    Calculate SHA-256 without leaving the uploaded
    file pointer at the end of the stream.
    """

    digest = hashlib.sha256()

    try:
        file.seek(0)

        if hasattr(
            file,
            "chunks",
        ):
            for chunk in file.chunks():
                digest.update(chunk)

        else:
            while True:
                chunk = file.read(
                    1024 * 1024
                )

                if not chunk:
                    break

                digest.update(chunk)

    finally:
        try:
            file.seek(0)
        except (
            AttributeError,
            OSError,
        ):
            pass

    return digest.hexdigest()


def _private_storage():
    return storages["private"]


def _signed_url_lifetime(
    expires,
):
    expires = int(
        expires
    )

    if expires <= 0:
        raise ValueError(
            (
                "Signed URL expiry must be "
                "greater than zero."
            )
        )

    if expires > 3600:
        raise ValueError(
            (
                "Signed verification document "
                "URLs may not exceed one hour."
            )
        )

    return expires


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

    This remains available for future integrations
    where another trusted service performs the upload.

    Normal seller uploads should use
    upload_verification_document().
    """

    with transaction.atomic():
        application = (
            VendorOnboardingApplication.objects
            .select_for_update()
            .get(
                pk=application.pk
            )
        )

        (
            VendorVerificationDocument.objects
            .filter(
                application=application,
                document_type=document_type,
                is_current=True,
            )
            .update(
                is_current=False
            )
        )

        return (
            VendorVerificationDocument.objects
            .create(
                application=application,
                document_type=document_type,
                original_filename=(
                    _safe_original_filename(
                        original_filename
                    )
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


def upload_verification_document(
    *,
    application,
    document_type,
    file,
    uploaded_by,
    expiry_date=None,
):
    """
    Validate and upload a vendor verification document
    into private object storage.

    The application row is locked so concurrent uploads
    cannot create multiple current documents for the same
    application/document type.

    Previous versions remain in private storage for
    onboarding history and audit purposes.
    """

    validate_private_document(
        file
    )

    original_filename = (
        _safe_original_filename(
            file.name
        )
    )

    mime_type = (
        getattr(
            file,
            "content_type",
            "",
        )
        or ""
    )

    file_size_bytes = getattr(
        file,
        "size",
        None,
    )

    checksum_sha256 = (
        _file_sha256(
            file
        )
    )

    storage = _private_storage()

    saved_name = None

    try:
        with transaction.atomic():
            application = (
                VendorOnboardingApplication
                .objects
                .select_for_update()
                .select_related(
                    "vendor"
                )
                .get(
                    pk=application.pk
                )
            )

            _require_document_manager(
                user=uploaded_by,
                vendor=application.vendor,
            )

            if (
                application.status
                not in DOCUMENT_UPLOAD_STATUSES
            ):
                raise ValueError(
                    (
                        "Verification documents "
                        "can only be uploaded while "
                        "onboarding is in DRAFT or "
                        "ACTION_REQUIRED status."
                    )
                )

            object_key = (
                private_file_upload_path(
                    namespace=(
                        "vendor-verification"
                    ),
                    owner_id=(
                        application.id
                    ),
                    filename=(
                        original_filename
                    ),
                )
            )

            file.seek(0)

            saved_name = storage.save(
                object_key,
                file,
            )

            (
                VendorVerificationDocument
                .objects
                .filter(
                    application=application,
                    document_type=(
                        document_type
                    ),
                    is_current=True,
                )
                .update(
                    is_current=False
                )
            )

            document = (
                VendorVerificationDocument
                .objects
                .create(
                    application=application,
                    document_type=(
                        document_type
                    ),
                    original_filename=(
                        original_filename
                    ),
                    storage_key=(
                        saved_name
                    ),
                    mime_type=mime_type,
                    file_size_bytes=(
                        file_size_bytes
                    ),
                    checksum_sha256=(
                        checksum_sha256
                    ),
                    expiry_date=(
                        expiry_date
                    ),
                    uploaded_by=(
                        uploaded_by
                    ),
                    status=(
                        VendorVerificationDocument
                        .Status
                        .PENDING_REVIEW
                    ),
                    is_current=True,
                )
            )

        return document

    except Exception:
        if saved_name:
            try:
                storage.delete(
                    saved_name
                )
            except Exception:
                pass

        raise


def verification_document_download_url(
    *,
    document,
    user,
    expires=300,
):
    """
    Generate a short-lived signed URL after checking
    authorization against the document's vendor.

    The client never supplies a storage key.
    """

    document = (
        VendorVerificationDocument.objects
        .select_related(
            "application",
            "application__vendor",
        )
        .get(
            pk=document.pk
        )
    )

    _require_document_manager(
        user=user,
        vendor=(
            document
            .application
            .vendor
        ),
    )

    if not document.storage_key:
        raise ValueError(
            (
                "This verification document "
                "has no stored file."
            )
        )

    lifetime = (
        _signed_url_lifetime(
            expires
        )
    )

    storage = _private_storage()

    return storage.url(
        document.storage_key,
        expire=lifetime,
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

    document.reviewed_at = (
        timezone.now()
    )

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

    return document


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

    document.reviewed_at = (
        timezone.now()
    )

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

    return document