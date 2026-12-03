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
from apps.rentals.models import (
    RentalConditionEvidence,
)


@receiver(
    post_delete,
    sender=RentalConditionEvidence,
)
def cleanup_rental_condition_evidence(
    sender,
    instance,
    **kwargs,
):
    """
    Remove storage objects owned by rental evidence
    after the database deletion commits.

    Covers:
    - legacy/final private file
    - pending quarantine object
    - promoted private object before finalizer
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