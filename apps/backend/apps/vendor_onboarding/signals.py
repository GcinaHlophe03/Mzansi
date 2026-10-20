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
from apps.uploads.models import (
    QuarantinedUpload,
)
from apps.vendor_onboarding.models import (
    VendorVerificationDocument,
)


@receiver(
    post_delete,
    sender=VendorVerificationDocument,
)
def cleanup_verification_document(
    sender,
    instance,
    **kwargs,
):
    """
    Remove storage objects associated with a deleted
    verification document.

    The private destination may not exist yet for a
    pending upload, which is safe.

    A quarantine object must also be removed if the
    document is deleted before scanning completes.
    """

    if instance.storage_key:
        delete_storage_name_after_commit(
            storage=private_storage(),
            name=instance.storage_key,
        )

    if not instance.quarantined_upload_id:
        return

    upload = (
        QuarantinedUpload.objects
        .filter(
            pk=instance.quarantined_upload_id,
        )
        .only(
            "quarantine_key",
        )
        .first()
    )

    if (
        upload
        and upload.quarantine_key
    ):
        delete_storage_name_after_commit(
            storage=quarantine_storage(),
            name=upload.quarantine_key,
        )