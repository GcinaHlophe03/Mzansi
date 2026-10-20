from django.db.models.signals import (
    post_delete,
)
from django.dispatch import receiver

from apps.common.files.lifecycle import (
    delete_storage_name_after_commit,
)
from apps.common.files.storage import (
    private_storage,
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
    delete_storage_name_after_commit(
        storage=private_storage(),
        name=instance.storage_key,
    )