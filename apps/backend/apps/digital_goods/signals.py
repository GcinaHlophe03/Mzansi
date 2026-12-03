from django.db.models.signals import (
    post_delete,
)
from django.dispatch import receiver

from apps.common.files.lifecycle import (
    delete_storage_name_after_commit,
)
from apps.common.files.storage import (
    private_storage,
    quarantine_storage,
)
from apps.digital_goods.models import (
    DigitalAsset,
)


@receiver(
    post_delete,
    sender=DigitalAsset,
)
def cleanup_digital_asset_file(
    sender,
    instance,
    **kwargs,
):
    """
    Remove storage objects owned by a digital asset.

    Covers:
    - legacy/final private file
    - pending quarantine file
    - promoted private file before finalization

    QuarantinedUpload metadata is retained.
    """

    if instance.storage_key:
        delete_storage_name_after_commit(
            storage=private_storage(),
            name=instance.storage_key,
        )

    if not instance.quarantined_upload_id:
        return

    upload = instance.quarantined_upload

    delete_storage_name_after_commit(
        storage=quarantine_storage(),
        name=upload.quarantine_key,
    )

    delete_storage_name_after_commit(
        storage=private_storage(),
        name=upload.destination_key,
    )