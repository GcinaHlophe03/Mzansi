from pathlib import Path

from django.db import transaction


from django.db import transaction

from apps.common.files.paths import (
    private_file_upload_path,
)
from apps.uploads.tasks import (
    enqueue_quarantined_upload_workflow,
)
from apps.common.files.private import (
    private_download_url,
)
from apps.common.files.storage import (
    quarantine_storage,
)
from apps.common.files.validators import (
    validate_private_attachment,
)
from apps.quotes.models import (
    QuoteRequest,
    QuoteRequestAttachment,
)
from apps.quotes.tasks import (
    finalize_quote_attachment_scan,
)
from apps.uploads.models import (
    QuarantinedUpload,
)
from apps.uploads.services.quarantine_service import (
    stage_quarantined_upload,
)
from apps.uploads.tasks import (
    scan_quarantined_upload,
)
from apps.api.permissions import (
    ORDER_MANAGEMENT_ROLES,
    user_has_vendor_role,
)
from apps.common.files.private import (
    private_download_url,
)

from apps.common.files.validators import (
    validate_private_attachment,
)
from apps.quotes.models import (
    QuoteRequest,
    QuoteRequestAttachment,
)


def _safe_filename(
    filename,
):
    return (
        Path(
            filename or "attachment"
        )
        .name[:255]
    )


def _vendor_id(
    quote_request,
):
    return (
        quote_request
        .service
        .offering
        .store
        .vendor_id
    )


def user_can_access_quote_request(
    *,
    quote_request,
    user,
):
    if (
        quote_request.customer_id
        == user.id
    ):
        return True

    return user_has_vendor_role(
        user=user,
        vendor_id=(
            _vendor_id(
                quote_request
            )
        ),
        roles=(
            ORDER_MANAGEMENT_ROLES
        ),
    )


def upload_quote_attachment(
    *,
    quote_request,
    file,
    user,
):
    """
    Stage a quote attachment in quarantine.

    The attachment is not downloadable until the
    asynchronous malware scan promotes it into
    trusted private storage.
    """

    validate_private_attachment(
        file
    )

    original_filename = (
        _safe_filename(
            file.name
        )
    )

    quarantined_upload = None

    try:
        with transaction.atomic():
            quote_request = (
                QuoteRequest.objects
                .select_for_update()
                .select_related(
                    "customer",
                    "service",
                    "service__offering",
                    "service__offering__store",
                )
                .get(
                    pk=quote_request.pk
                )
            )

            if (
                quote_request.customer_id
                != user.id
            ):
                raise PermissionError(
                    (
                        "Only the customer who "
                        "created this quote request "
                        "may upload attachments."
                    )
                )

            if (
                quote_request.status
                != QuoteRequest.Status.OPEN
            ):
                raise ValueError(
                    (
                        "Attachments can only "
                        "be added while the quote "
                        "request is open."
                    )
                )

            destination_key = (
                private_file_upload_path(
                    namespace=(
                        "quote-attachments"
                    ),
                    owner_id=(
                        quote_request.id
                    ),
                    filename=(
                        original_filename
                    ),
                )
            )

            quarantined_upload = (
                stage_quarantined_upload(
                    file=file,
                    purpose=(
                        "quote_request_attachment"
                    ),
                    destination_key=(
                        destination_key
                    ),
                    created_by=user,
                    enqueue_scan=False,
                )
            )

            attachment = (
                QuoteRequestAttachment.objects
                .create(
                    quote_request=(
                        quote_request
                    ),
                    original_filename=(
                        original_filename
                    ),
                    mime_type=(
                        quarantined_upload
                        .mime_type
                    ),
                    file_size_bytes=(
                        quarantined_upload
                        .size_bytes
                    ),
                    checksum_sha256=(
                        quarantined_upload
                        .checksum_sha256
                    ),
                    quarantined_upload=(
                        quarantined_upload
                    ),
                )
            )

            transaction.on_commit(
                lambda: enqueue_quarantined_upload_workflow(
                    upload_id=upload_id,
                    include_scan=True,
                ),
                robust=True,
            )

        return attachment

    except Exception:
        if quarantined_upload is not None:
            try:
                quarantine_storage().delete(
                    quarantined_upload
                    .quarantine_key
                )
            except Exception:
                pass

        raise

def quote_attachment_download_url(
    *,
    attachment,
    user,
    expires=300,
):
    attachment = (
    QuoteRequestAttachment.objects
    .select_related(
        "quarantined_upload",
        "quote_request",
        "quote_request__customer",
        "quote_request__service",
        (
            "quote_request__service"
            "__offering"
        ),
        (
            "quote_request__service"
            "__offering__store"
        ),
    )
    .get(
        pk=attachment.pk
    )
)

    if not user_can_access_quote_request(
        quote_request=(
            attachment.quote_request
        ),
        user=user,
    ):
        raise PermissionError(
            (
                "You do not have permission "
                "to access this attachment."
            )
        )
    if not attachment.file:
               raise ValueError(
            (
                "This attachment does not have "
                "an available file."
            )
        )
    

    return private_download_url(
        file=attachment.file,
        expires=expires,
    )


