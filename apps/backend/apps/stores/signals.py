from django.db.models.signals import (
    post_delete,
)
from django.dispatch import receiver

from apps.common.files.lifecycle import (
    delete_file_after_commit,
)
from apps.stores.models import (
    Store,
)


@receiver(
    post_delete,
    sender=Store,
)
def cleanup_store_media(
    sender,
    instance,
    **kwargs,
):
    delete_file_after_commit(
        file=instance.logo
    )

    delete_file_after_commit(
        file=instance.banner
    )