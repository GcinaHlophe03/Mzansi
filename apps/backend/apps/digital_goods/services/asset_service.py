

from apps.common.files.storage import (
    private_storage,
    quarantine_storage,
)
from apps.digital_goods.tasks import (
    finalize_digital_asset_scan,
)
from apps.uploads.tasks import (
    enqueue_quarantined_upload_workflow,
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



def upload_digital_asset(
    *,
    digital_product,
    file,
    name,
    sort_order=0,
    user=None,
):
    """
    Stage a paid digital asset in quarantine.

    The asset remains inactive until the asynchronous
    malware scanner promotes it into trusted private
    storage.
    """

    validate_private_attachment(
        file
    )

    original_filename = (
        _safe_filename(
            file.name
        )
    )

    destination_key = (
        digital_asset_storage_key(
            digital_product_id=(
                digital_product.id
            ),
            filename=(
                original_filename
            ),
        )
    )

    quarantined_upload = None

    try:
        with transaction.atomic():
            quarantined_upload = (
                stage_quarantined_upload(
                    file=file,
                    purpose="digital_asset",
                    destination_key=(
                        destination_key
                    ),
                    created_by=user,
                    enqueue_scan=False,
                )
            )

            asset = (
                DigitalAsset.objects.create(
                    digital_product=(
                        digital_product
                    ),
                    name=name.strip(),
                    storage_key=(
                        quarantined_upload
                        .destination_key
                    ),
                    quarantined_upload=(
                        quarantined_upload
                    ),
                    original_filename=(
                        original_filename
                    ),
                    mime_type=(
                        (
                            quarantined_upload
                            .mime_type
                        )
                        or ""
                    )[:150],
                    file_size_bytes=(
                        quarantined_upload
                        .size_bytes
                    ),
                    checksum_sha256=(
                        quarantined_upload
                        .checksum_sha256
                    ),
                    sort_order=sort_order,

                    # A pending upload must never
                    # appear to customers.
                    is_active=False,
                )
            )

            asset_id = str(
                asset.id
            )

            upload_id = str(
                quarantined_upload.id
            )

            transaction.on_commit(
                lambda: enqueue_quarantined_upload_workflow(
                    upload_id=upload_id,
                    include_scan=True,
                ),
                robust=True,
            )

        return asset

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
    .select_related(
        "quarantined_upload"
    )
    .get(
            pk=asset_id,
            digital_product_id=(
                entitlement
                .digital_product_id
            ),
        )
    )

    if asset.quarantined_upload_id:
     upload = (
        asset.quarantined_upload
    )

    if (
        upload.status
        != QuarantinedUpload.Status.CLEAN
    ):
        if (
            upload.status
            == QuarantinedUpload.Status.INFECTED
        ):
            raise ValueError(
                (
                    "Digital asset was rejected "
                    "during security scanning."
                )
            )

        raise ValueError(
            (
                "Digital asset is still being "
                "security-checked."
            )
        )

    if not asset.is_active:
      raise ValueError(
        "Asset is unavailable."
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