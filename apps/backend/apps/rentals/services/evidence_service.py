from pathlib import Path

from django.db import transaction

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
    validate_private_image(
        file
    )

    evidence = None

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

            evidence = (
                RentalConditionEvidence(
                    reservation=reservation,
                    evidence_type=(
                        evidence_type
                    ),
                    original_filename=(
                        _safe_filename(
                            file.name
                        )
                    ),
                    note=note,
                    uploaded_by=user,
                    uploaded_as=(
                        actor_type
                    ),
                )
            )

            evidence.file = file

            evidence.full_clean()

            evidence.save()

        return evidence

    except Exception:
        if evidence is not None:
            field_file = evidence.file

            if (
                field_file
                and getattr(
                    field_file,
                    "_committed",
                    False,
                )
                and field_file.name
            ):
                try:
                    (
                        field_file
                        .storage
                        .delete(
                            field_file.name
                        )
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

    return private_download_url(
        file=evidence.file,
        expires=expires,
    )