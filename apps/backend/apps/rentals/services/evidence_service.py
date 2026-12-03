from pathlib import Path

from django.db import transaction


from apps.common.files.paths import (
    private_file_upload_path,
)
from apps.common.files.storage import (
    quarantine_storage,
)
from apps.rentals.tasks import (
    finalize_rental_evidence_scan,
)
from apps.uploads.models import (
    QuarantinedUpload,
)
from apps.uploads.services.quarantine_service import (
    stage_quarantined_upload,
)
from apps.uploads.tasks import (
    scan_quarantined_upload,
)
from apps.api.permissions import (
    ORDER_MANAGEMENT_ROLES,
    user_has_vendor_role,
)
from apps.common.files.private import (
    private_download_url,
)
from apps.common.files.validators import (
    validate_private_image,
)
from apps.rentals.models import (
    RentalConditionEvidence,
    RentalReservation,
)


ALLOWED_EVIDENCE_STATUSES = {
    RentalReservation.Status.CONFIRMED,
    RentalReservation.Status.ACTIVE,
    RentalReservation.Status.COMPLETED,
}


def _safe_filename(
    filename,
):
    return (
        Path(
            filename or "evidence"
        )
        .name[:255]
    )


def _vendor_id(
    reservation,
):
    return (
        reservation
        .rental
        .offering
        .store
        .vendor_id
    )


def user_can_access_rental_evidence(
    *,
    reservation,
    user,
):
    if (
        reservation.customer_id
        == user.id
    ):
        return True

    return user_has_vendor_role(
        user=user,
        vendor_id=(
            _vendor_id(
                reservation
            )
        ),
        roles=(
            ORDER_MANAGEMENT_ROLES
        ),
    )


def _uploaded_as(
    *,
    reservation,
    user,
):
    if (
        reservation.customer_id
        == user.id
    ):
        return (
            RentalConditionEvidence
            .UploadedAs
            .CUSTOMER
        )

    vendor_id = (
        _vendor_id(
            reservation
        )
    )

    if user_has_vendor_role(
        user=user,
        vendor_id=vendor_id,
        roles=(
            ORDER_MANAGEMENT_ROLES
        ),
    ):
        return (
            RentalConditionEvidence
            .UploadedAs
            .VENDOR
        )

    raise PermissionError(
        (
            "You do not have permission "
            "to upload rental evidence."
        )
    )


def upload_rental_evidence(
    *,
    reservation,
    evidence_type,
    file,
    user,
    note="",
):
    """
    Stage rental condition evidence in quarantine.

    The evidence is only attached to trusted private
    storage after asynchronous malware scanning.
    """

    validate_private_image(
        file
    )

    original_filename = (
        _safe_filename(
            file.name
        )
    )

    quarantined_upload = None

    try:
        with transaction.atomic():
            reservation = (
                RentalReservation.objects
                .select_for_update()
                .select_related(
                    "customer",
                    "rental",
                    "rental__offering",
                    "rental__offering__store",
                )
                .get(
                    pk=reservation.pk
                )
            )

            actor_type = _uploaded_as(
                reservation=reservation,
                user=user,
            )

            if (
                reservation.status
                not in ALLOWED_EVIDENCE_STATUSES
            ):
                raise ValueError(
                    (
                        "Rental evidence may only "
                        "be uploaded for confirmed, "
                        "active or completed rentals."
                    )
                )

            destination_key = (
                private_file_upload_path(
                    namespace="rental-evidence",
                    owner_id=reservation.id,
                    filename=original_filename,
                )
            )

            quarantined_upload = (
                stage_quarantined_upload(
                    file=file,
                    purpose=(
                        "rental_condition_evidence"
                    ),
                    destination_key=(
                        destination_key
                    ),
                    created_by=user,
                    enqueue_scan=False,
                )
            )

            evidence = (
                RentalConditionEvidence.objects
                .create(
                    reservation=reservation,
                    evidence_type=evidence_type,
                    original_filename=(
                        original_filename
                    ),
                    mime_type=(
                        quarantined_upload
                        .mime_type
                    ),
                    file_size_bytes=(
                        quarantined_upload
                        .size_bytes
                    ),
                    checksum_sha256=(
                        quarantined_upload
                        .checksum_sha256
                    ),
                    note=note,
                    uploaded_by=user,
                    uploaded_as=actor_type,
                    quarantined_upload=(
                        quarantined_upload
                    ),
                )
            )

            evidence_id = str(
                evidence.id
            )

            upload_id = str(
                quarantined_upload.id
            )

            transaction.on_commit(
                lambda: enqueue_quarantined_upload_workflow(
                                      upload_id=upload_id,
                                      include_scan=True,
                             ),
                robust=True,
            )

        return evidence

    except Exception:
        if quarantined_upload is not None:
            try:
                quarantine_storage().delete(
                    quarantined_upload
                    .quarantine_key
                )
            except Exception:
                pass

        raise

def rental_evidence_download_url(
    *,
    evidence,
    user,
    expires=300,
):
    evidence = (
        RentalConditionEvidence.objects
        .select_related(
            "quarantined_upload",
            "reservation",
            "reservation__customer",
            "reservation__rental",
            (
                "reservation__rental"
                "__offering"
            ),
            (
                "reservation__rental"
                "__offering__store"
            ),
        )
        .get(
            pk=evidence.pk
        )
    )

    if not (
        user_can_access_rental_evidence(
            reservation=(
                evidence.reservation
            ),
            user=user,
        )
    ):
        raise PermissionError(
            (
                "You do not have permission "
                "to access this rental evidence."
            )
        )

    if evidence.quarantined_upload_id:
     upload = (
        evidence.quarantined_upload
    )

    if (
        upload.status
        != QuarantinedUpload.Status.CLEAN
    ):
        if (
            upload.status
            == QuarantinedUpload.Status.INFECTED
        ):
            raise ValueError(
                (
                    "This rental evidence was "
                    "rejected during security "
                    "scanning."
                )
            )

        raise ValueError(
            (
                "This rental evidence is still "
                "being security-checked."
            )
        )

    if not evidence.file:
      raise ValueError(
        (
            "This rental evidence does not "
            "have an available file."
        )
    )

    return private_download_url(
        file=evidence.file,
        expires=expires,
    )