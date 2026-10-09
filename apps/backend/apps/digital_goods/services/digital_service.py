import secrets
from datetime import timedelta

from django.contrib.auth.hashers import (
    check_password,
    make_password,
)
from django.db import transaction
from django.utils import timezone

from apps.digital_goods.models import (
    DigitalDownloadEvent,
    DigitalEntitlement,
    DigitalLicense,
)


def generate_license_key():
    return secrets.token_urlsafe(24)


@transaction.atomic
def grant_entitlement(
    *,
    digital_product,
    customer,
    source_reference="",
):
    expires_at = None

    if (
        digital_product
        .entitlement_lifetime_days
        is not None
    ):
        expires_at = (
            timezone.now()
            + timedelta(
                days=(
                    digital_product
                    .entitlement_lifetime_days
                )
            )
        )

    entitlement = (
        DigitalEntitlement.objects.create(
            customer=customer,
            digital_product=digital_product,
            source_reference=source_reference,
            expires_at=expires_at,
            max_downloads=(
                digital_product
                .max_downloads_per_entitlement
            ),
        )
    )

    raw_license_key = None

    if digital_product.requires_license_key:
        raw_license_key = generate_license_key()

        DigitalLicense.objects.create(
            entitlement=entitlement,
            key_hash=make_password(
                raw_license_key
            ),
            key_last4=raw_license_key[-4:],
        )

    return (
        entitlement,
        raw_license_key,
    )


def verify_license_key(
    *,
    license_record,
    submitted_key,
):
    if license_record.status != (
        DigitalLicense.Status.ACTIVE
    ):
        return False

    return check_password(
        submitted_key,
        license_record.key_hash,
    )


@transaction.atomic
def record_download(
    *,
    entitlement,
    asset,
):
    entitlement = (
        DigitalEntitlement.objects
        .select_for_update()
        .get(pk=entitlement.pk)
    )

    if entitlement.status != (
        DigitalEntitlement.Status.ACTIVE
    ):
        raise ValueError(
            "Entitlement is not active."
        )

    if (
        entitlement.expires_at
        and entitlement.expires_at
        <= timezone.now()
    ):
        entitlement.status = (
            DigitalEntitlement.Status.EXPIRED
        )

        entitlement.save(
            update_fields=["status"]
        )

        raise ValueError(
            "Entitlement has expired."
        )

    if (
        entitlement.max_downloads
        is not None
        and entitlement.downloads_used
        >= entitlement.max_downloads
    ):
        raise ValueError(
            "Download limit has been reached."
        )

    if (
        asset.digital_product_id
        != entitlement.digital_product_id
    ):
        raise ValueError(
            "Asset does not belong to this "
            "digital product."
        )

    if not asset.is_active:
        raise ValueError(
            "Asset is unavailable."
        )

    entitlement.downloads_used += 1

    entitlement.save(
        update_fields=[
            "downloads_used",
        ]
    )

    return DigitalDownloadEvent.objects.create(
        entitlement=entitlement,
        asset=asset,
    )