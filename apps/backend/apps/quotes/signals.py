from django.db.models.signals import (
    post_delete,
)
from django.dispatch import receiver

from apps.common.files.lifecycle import (
    delete_file_after_commit,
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
    delete_file_after_commit(
        file=instance.file
    )