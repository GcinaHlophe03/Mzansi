from django.db.models.signals import (
    post_delete,
)
from django.dispatch import receiver

from apps.common.files.lifecycle import (
    delete_file_after_commit,
    delete_storage_name_after_commit,
)
from apps.common.files.storage import (
    private_storage,
    quarantine_storage,
)
from apps.quotes.models import (
    QuoteRequestAttachment,
)


@receiver(
    post_delete,
    sender=QuoteRequestAttachment,
)
def cleanup_quote_attachment(
    sender,
    instance,
    **kwargs,
):
    """
    Clean every storage object owned by a quote
    attachment after its DB deletion commits.

    This covers:
    - legacy/private FieldFile objects
    - pending quarantine objects
    - promoted private objects not yet attached
      to the FileField by the finalizer
    """

    delete_file_after_commit(
        file=instance.file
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