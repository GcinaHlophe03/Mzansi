from celery import shared_task
from django.db import transaction

from apps.common.files.storage import (
    private_storage,
    quarantine_storage,
)
from apps.digital_goods.models import (
    DigitalAsset,
)
from apps.uploads.models import (
    QuarantinedUpload,
)


def _delete_storage_objects(
    *,
    quarantine_key,
    destination_key,
):
    try:
        quarantine_storage().delete(
            quarantine_key
        )
    except Exception:
        pass

    try:
        private_storage().delete(
            destination_key
        )
    except Exception:
        pass


@shared_task(
    name=(
        "apps.digital_goods.tasks."
        "finalize_digital_asset_scan"
    )
)
def finalize_digital_asset_scan(
    asset_id,
    upload_id,
):
    """
    Activate a digital asset only after its upload
    has been scanned and promoted to private storage.

    upload_id is passed separately so cleanup can
    still occur if the asset is deleted while the
    scanner is running.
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
                "asset_id": str(asset_id),
                "status": "UPLOAD_MISSING",
            }

        try:
            asset = (
                DigitalAsset.objects
                .select_for_update()
                .get(
                    pk=asset_id
                )
            )

        except DigitalAsset.DoesNotExist:
            cleanup_keys = (
                upload.quarantine_key,
                upload.destination_key,
            )

        else:
            if (
                asset.quarantined_upload_id
                != upload.id
            ):
                return {
                    "asset_id": str(asset.id),
                    "status": "STALE",
                }

            if (
                upload.status
                == QuarantinedUpload.Status.CLEAN
            ):
                if (
                    asset.storage_key
                    != upload.destination_key
                ):
                    return {
                        "asset_id": str(asset.id),
                        "status": (
                            "INVALID_DESTINATION"
                        ),
                    }

                asset.is_active = True

                asset.save(
                    update_fields=[
                        "is_active",
                    ]
                )

                return {
                    "asset_id": str(asset.id),
                    "status": "CLEAN",
                }

            if (
                upload.status
                == QuarantinedUpload.Status.INFECTED
            ):
                if asset.is_active:
                    asset.is_active = False

                    asset.save(
                        update_fields=[
                            "is_active",
                        ]
                    )

                return {
                    "asset_id": str(asset.id),
                    "status": "INFECTED",
                }

            return {
                "asset_id": str(asset.id),
                "status": "WAITING",
            }

    if cleanup_keys is not None:
        _delete_storage_objects(
            quarantine_key=(
                cleanup_keys[0]
            ),
            destination_key=(
                cleanup_keys[1]
            ),
        )

    return {
        "asset_id": str(asset_id),
        "status": "DELETED",
    }