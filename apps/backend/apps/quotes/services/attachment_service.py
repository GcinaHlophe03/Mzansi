from pathlib import Path

from django.db import transaction

from apps.api.permissions import (
    ORDER_MANAGEMENT_ROLES,
    user_has_vendor_role,
)
from apps.common.files.private import (
    private_download_url,
)
from apps.common.files.malware import (
    enforce_upload_malware_policy,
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
    Customers may add attachments while the
    quote request is still OPEN.
    """

    validate_private_attachment(
    file
    )

    enforce_upload_malware_policy(
    file
    )

    attachment = None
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

            attachment = (
                QuoteRequestAttachment(
                    quote_request=(
                        quote_request
                    ),
                    original_filename=(
                        _safe_filename(
                            file.name
                        )
                    ),
                )
            )

            attachment.file = file

            attachment.full_clean()

            attachment.save()

        return attachment

    except Exception:
        if attachment is not None:
            field_file = (
                attachment.file
            )

            if (
                field_file
                and getattr(
                    field_file,
                    "_committed",
                    False,
                )
                and field_file.name
            ):
                try:
                    field_file.storage.delete(
                        field_file.name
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

    return private_download_url(
        file=attachment.file,
        expires=expires,
    )