from pathlib import Path
from uuid import uuid4


def _safe_extension(
    filename,
):
    return (
        Path(filename)
        .suffix
        .lower()
    )


def offering_media_upload_path(
    instance,
    filename,
):
    if not instance.offering_id:
        raise ValueError(
            (
                "OfferingMedia must have an "
                "offering before a file can "
                "be uploaded."
            )
        )

    extension = _safe_extension(
        filename
    )

    return (
        f"offerings/"
        f"{instance.offering_id}/"
        f"{uuid4().hex}"
        f"{extension}"
    )


def store_logo_upload_path(
    instance,
    filename,
):
    if not instance.id:
        raise ValueError(
            (
                "Store must have an ID before "
                "a logo can be uploaded."
            )
        )

    extension = _safe_extension(
        filename
    )

    return (
        f"stores/"
        f"{instance.id}/"
        f"logo/"
        f"{uuid4().hex}"
        f"{extension}"
    )


def store_banner_upload_path(
    instance,
    filename,
):
    if not instance.id:
        raise ValueError(
            (
                "Store must have an ID before "
                "a banner can be uploaded."
            )
        )

    extension = _safe_extension(
        filename
    )

    return (
        f"stores/"
        f"{instance.id}/"
        f"banner/"
        f"{uuid4().hex}"
        f"{extension}"
    )

def private_file_upload_path(
    *,
    namespace,
    owner_id,
    filename,
):
    """
    Build an opaque private-storage object key.

    The original filename is deliberately not included
    because it may contain personal or sensitive data.
    """

    if not namespace:
        raise ValueError(
            "Private file namespace is required."
        )

    if not owner_id:
        raise ValueError(
            "Private file owner ID is required."
        )

    extension = _safe_extension(
        filename
    )

    return (
        f"{namespace}/"
        f"{owner_id}/"
        f"{uuid4().hex}"
        f"{extension}"
    )

def quote_attachment_upload_path(
    instance,
    filename,
):
    if not instance.quote_request_id:
        raise ValueError(
            (
                "Quote attachment must belong "
                "to a quote request before upload."
            )
        )

    return private_file_upload_path(
        namespace="quote-attachments",
        owner_id=(
            instance.quote_request_id
        ),
        filename=filename,
    )

def rental_evidence_upload_path(
    instance,
    filename,
):
    if not instance.reservation_id:
        raise ValueError(
            (
                "Rental evidence must belong "
                "to a reservation before upload."
            )
        )

    return private_file_upload_path(
        namespace="rental-evidence",
        owner_id=(
            instance.reservation_id
        ),
        filename=filename,
    )

def dispute_evidence_upload_path(
    instance,
    filename,
):
    if not instance.dispute_id:
        raise ValueError(
            (
                "Dispute evidence must belong "
                "to a dispute before upload."
            )
        )

    return private_file_upload_path(
        namespace="dispute-evidence",
        owner_id=instance.dispute_id,
        filename=filename,
    )


def report_evidence_upload_path(
    instance,
    filename,
):
    if not instance.report_id:
        raise ValueError(
            (
                "Report evidence must belong "
                "to a report before upload."
            )
        )

    return private_file_upload_path(
        namespace="moderation-report-evidence",
        owner_id=instance.report_id,
        filename=filename,
    )

def digital_asset_storage_key(
    *,
    digital_product_id,
    filename,
):
    if not digital_product_id:
        raise ValueError(
            (
                "Digital product ID "
                "is required."
            )
        )

    return private_file_upload_path(
        namespace="digital-assets",
        owner_id=digital_product_id,
        filename=filename,
    )    