from django.db.models.signals import (
    post_delete,
)
from django.dispatch import receiver

from apps.common.files.lifecycle import (
    delete_file_after_commit,
)
from apps.offerings.models import (
    OfferingMedia,
)


@receiver(
    post_delete,
    sender=OfferingMedia,
)
def cleanup_offering_media_file(
    sender,
    instance,
    **kwargs,
):
    delete_file_after_commit(
        file=instance.file
    )