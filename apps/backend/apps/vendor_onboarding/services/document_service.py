from pathlib import Path

from django.core.files.storage import (
    storages,
)
from django.db import transaction
from django.utils import timezone
from celery import chain
from apps.vendor_onboarding.tasks import (
    finalize_verification_document_scan,
)
from apps.uploads.models import (
    QuarantinedUpload,
)
from apps.common.files.paths import (
    private_file_upload_path,
)
from apps.common.files.validators import (
    validate_private_document,
)
from apps.common.files.storage import (
    quarantine_storage,
)
from apps.uploads.services.quarantine_service import (
    stage_quarantined_upload,
)
from apps.uploads.tasks import (
    scan_quarantined_upload,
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
    Validate and stage a vendor verification document
    for asynchronous malware scanning.

    The uploaded object enters quarantine first.

    It does not become the current reviewable KYC
    document until malware scanning succeeds.
    """

    validate_private_document(
        file
    )

    original_filename = (
        _safe_original_filename(
            file.name
        )
    )

    staged_upload = None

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

            destination_key = (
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

            staged_upload = (
                stage_quarantined_upload(
                    file=file,
                    purpose=(
                        "vendor_verification_document"
                    ),
                    destination_key=(
                        destination_key
                    ),
                    created_by=uploaded_by,
                    enqueue_scan=False,
                )
            )

            document = (
                VendorVerificationDocument
                .objects
                .create(
                    application=application,
                    document_type=document_type,
                    original_filename=(
                        staged_upload
                        .original_filename
                    ),
                    storage_key=(
                        staged_upload
                        .destination_key
                    ),
                    mime_type=(
                        staged_upload.mime_type
                    ),
                    file_size_bytes=(
                        staged_upload.size_bytes
                    ),
                    checksum_sha256=(
                        staged_upload
                        .checksum_sha256
                    ),
                    expiry_date=expiry_date,
                    uploaded_by=uploaded_by,
                    status=(
                        VendorVerificationDocument
                        .Status
                        .UPLOADED
                    ),

                    # Do not supersede the currently
                    # trusted KYC document yet.
                    is_current=False,

                    quarantined_upload=(
                        staged_upload
                    ),
                )
            )

            upload_id = str(
                staged_upload.id
            )

            transaction.on_commit(
    lambda upload_id=upload_id: (
        chain(
            scan_quarantined_upload.s(
                upload_id
            ),
            (
                finalize_verification_document_scan
                .si(
                    upload_id
                )
            ),
        ).delay()
    ),
    robust=True,
)

        return document

    except Exception:
        # stage_quarantined_upload() compensates its
        # own failures. This handles a later failure
        # in this outer domain transaction.
        if staged_upload is not None:
            try:
                quarantine_storage().delete(
                    staged_upload
                    .quarantine_key
                )
            except Exception:
                pass

        raise


def verification_document_download_url(
    *,
    document,
    user,
    expires=300,
    staff_review=False,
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
            "quarantined_upload",
        )
        .get(
            pk=document.pk
        )
    )

    if staff_review:
        if not (user.is_authenticated and user.is_active and user.is_staff and user.has_perms([
            "stores.view_store", "vendors.view_vendor", "vendor_onboarding.view_vendorverificationdocument",
        ])):
            raise VendorOnboardingPermissionDenied("You do not have permission to view verification documents.")
    else:
        _require_document_manager(user=user, vendor=document.application.vendor)

    # New quarantine security check goes HERE.
    if (
        document.quarantined_upload_id
        and
        document.quarantined_upload.status
        != QuarantinedUpload.Status.CLEAN
    ):
        raise ValueError(
            (
                "This verification document "
                "has not passed security "
                "processing."
            )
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