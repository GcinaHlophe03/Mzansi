import hashlib
from pathlib import Path

from django.db import transaction

from apps.common.files.paths import (
    digital_asset_storage_key,
)
from apps.common.files.private import (
    private_storage_key_url,
)
from apps.common.files.storage import (
    private_storage,
)
from apps.common.files.malware import (
    enforce_upload_malware_policy,
)
from apps.common.files.validators import (
    validate_private_attachment,
)
from apps.digital_goods.models import (
    DigitalAsset,
    DigitalEntitlement,
)
from apps.digital_goods.services.digital_service import (
    record_download,
)


def _safe_filename(
    filename,
):
    normalized = (
        str(
            filename
            or "digital-asset"
        )
        .replace("\\", "/")
    )

    return (
        Path(normalized)
        .name[:255]
    )


def _sha256(
    file,
):
    digest = hashlib.sha256()

    try:
        file.seek(0)

        if hasattr(
            file,
            "chunks",
        ):
            for chunk in file.chunks():
                digest.update(
                    chunk
                )

        else:
            while True:
                chunk = file.read(
                    1024 * 1024
                )

                if not chunk:
                    break

                digest.update(
                    chunk
                )

    finally:
        try:
            file.seek(0)
        except (
            AttributeError,
            OSError,
        ):
            pass

    return digest.hexdigest()


def upload_digital_asset(
    *,
    digital_product,
    file,
    name,
    sort_order=0,
):
    """
    Upload a vendor's paid digital asset.

    The object key is always generated server-side.
    """

    validate_private_attachment(
    file
)

    enforce_upload_malware_policy(
    file
)

    original_filename = (
        _safe_filename(
            file.name
        )
    )

    checksum = _sha256(
        file
    )

    requested_key = (
        digital_asset_storage_key(
            digital_product_id=(
                digital_product.id
            ),
            filename=(
                original_filename
            ),
        )
    )

    storage = private_storage()

    saved_key = None

    try:
        saved_key = storage.save(
            requested_key,
            file,
        )

        with transaction.atomic():
            asset = (
                DigitalAsset.objects
                .create(
                    digital_product=(
                        digital_product
                    ),
                    name=name.strip(),
                    storage_key=saved_key,
                    original_filename=(
                        original_filename
                    ),
                    mime_type=(
                        getattr(
                            file,
                            "content_type",
                            "",
                        )
                        or ""
                    ),
                    file_size_bytes=(
                        getattr(
                            file,
                            "size",
                            None,
                        )
                    ),
                    checksum_sha256=(
                        checksum
                    ),
                    sort_order=sort_order,
                    is_active=True,
                )
            )

        return asset

    except Exception:
        if saved_key:
            try:
                storage.delete(
                    saved_key
                )
            except Exception:
                pass

        raise


@transaction.atomic
def deactivate_digital_asset(
    *,
    asset,
):
    """
    Stop future downloads without destroying
    historical download-event references.
    """

    asset = (
        DigitalAsset.objects
        .select_for_update()
        .get(
            pk=asset.pk
        )
    )

    asset.is_active = False

    asset.save(
        update_fields=[
            "is_active",
        ]
    )

    return asset


def issue_digital_download(
    *,
    entitlement_id,
    asset_id,
    customer,
    expires=300,
):
    """
    Authorize one download and return a short-lived URL.

    URL generation happens before the download counter
    mutation. The URL is never returned if record_download()
    subsequently rejects access.
    """

    entitlement = (
        DigitalEntitlement.objects
        .select_related(
            "digital_product",
        )
        .get(
            pk=entitlement_id,
            customer=customer,
        )
    )

    asset = (
        DigitalAsset.objects
        .get(
            pk=asset_id,
            digital_product_id=(
                entitlement
                .digital_product_id
            ),
        )
    )

    expected_prefix = (
        "digital-assets/"
        f"{entitlement.digital_product_id}/"
    )

    if not (
        asset.storage_key.startswith(
            expected_prefix
        )
    ):
        raise ValueError(
            (
                "Digital asset has an invalid "
                "private storage reference."
            )
        )

    storage = private_storage()

    if not storage.exists(
        asset.storage_key
    ):
        raise ValueError(
            (
                "Digital asset file "
                "is unavailable."
            )
        )

    # Create the URL first, but do not expose it yet.
    signed_url = (
        private_storage_key_url(
            storage_key=(
                asset.storage_key
            ),
            expires=expires,
        )
    )

    # This performs the authoritative locked checks:
    # status, expiry, max downloads, product match,
    # asset active status.
    event = record_download(
        entitlement=entitlement,
        asset=asset,
    )

    entitlement.refresh_from_db(
        fields=[
            "downloads_used",
            "max_downloads",
        ]
    )

    downloads_remaining = None

    if (
        entitlement.max_downloads
        is not None
    ):
        downloads_remaining = max(
            entitlement.max_downloads
            - entitlement.downloads_used,
            0,
        )

    return {
        "url": signed_url,
        "expires_in": expires,
        "download_event_id": (
            event.id
        ),
        "downloads_used": (
            entitlement
            .downloads_used
        ),
        "downloads_remaining": (
            downloads_remaining
        ),
    }