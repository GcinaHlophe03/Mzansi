from django.db.models.signals import (
    post_delete,
)
from django.dispatch import receiver

from apps.common.files.lifecycle import (
    delete_file_after_commit,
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
    delete_file_after_commit(
        file=instance.file
    )