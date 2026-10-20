from pathlib import Path

from django.db import transaction

from apps.common.files.validators import (
    PUBLIC_DOCUMENT_EXTENSIONS,
    PUBLIC_IMAGE_EXTENSIONS,
    PUBLIC_VIDEO_EXTENSIONS,
)
from apps.offerings.models import (
    Offering,
    OfferingMedia,
)

from apps.common.files.validators import (
    validate_public_media_kind,
)


def validate_media_type(
    *,
    file,
    media_type,
):
    extension = (
        Path(file.name)
        .suffix
        .lower()
    )

    if (
        media_type
        == OfferingMedia.MediaType.IMAGE
        and extension
        not in PUBLIC_IMAGE_EXTENSIONS
    ):
        raise ValueError(
            "IMAGE media must use an image format."
        )

    if (
        media_type
        == OfferingMedia.MediaType.VIDEO
        and extension
        not in PUBLIC_VIDEO_EXTENSIONS
    ):
        raise ValueError(
            "VIDEO media must use a video format."
        )

    if (
        media_type
        == OfferingMedia.MediaType.OTHER
        and extension
        not in PUBLIC_DOCUMENT_EXTENSIONS
    ):
        raise ValueError(
            "OTHER media currently supports PDF only."
        )


@transaction.atomic
def create_offering_media(
    *,
    offering,
    file,
    media_type,
    alt_text="",
    sort_order=0,
    is_primary=False,
):
    validate_public_media_kind(
        file=file,
        media_type=media_type,
    )
    
    offering = (
        Offering.objects
        .select_for_update()
        .get(pk=offering.pk)
    )

    validate_media_type(
        file=file,
        media_type=media_type,
    )

    existing_media = (
        OfferingMedia.objects
        .select_for_update()
        .filter(
            offering=offering
        )
    )

    should_be_primary = (
        is_primary
        or not existing_media.exists()
    )

    if should_be_primary:
        existing_media.filter(
            is_primary=True
        ).update(
            is_primary=False
        )

    media = OfferingMedia(
        offering=offering,
        file=file,
        media_type=media_type,
        alt_text=alt_text,
        sort_order=sort_order,
        is_primary=should_be_primary,
    )

    media.full_clean()
    media.save()

    return media


@transaction.atomic
def delete_offering_media(
    *,
    media,
):
    offering = (
        Offering.objects
        .select_for_update()
        .get(pk=media.offering_id)
    )

    media = (
        OfferingMedia.objects
        .select_for_update()
        .get(
            pk=media.pk,
            offering=offering,
        )
    )

    was_primary = media.is_primary

    file_name = media.file.name
    storage = media.file.storage

    media.delete()

    if was_primary:
        replacement = (
            OfferingMedia.objects
            .filter(
                offering=offering
            )
            .order_by(
                "sort_order",
                "created_at",
            )
            .first()
        )

        if replacement:
            replacement.is_primary = True
            replacement.save(
                update_fields=[
                    "is_primary",
                ]
            )

    if file_name:
        transaction.on_commit(
            lambda: storage.delete(
                file_name
            )
        )


@transaction.atomic
def set_primary_offering_media(
    *,
    media,
):
    offering = (
        Offering.objects
        .select_for_update()
        .get(pk=media.offering_id)
    )

    media = (
        OfferingMedia.objects
        .select_for_update()
        .get(
            pk=media.pk,
            offering=offering,
        )
    )

    (
        OfferingMedia.objects
        .filter(
            offering=offering,
            is_primary=True,
        )
        .exclude(pk=media.pk)
        .update(
            is_primary=False
        )
    )

    if not media.is_primary:
        media.is_primary = True
        media.save(
            update_fields=[
                "is_primary",
            ]
        )

    return media


@transaction.atomic
def reorder_offering_media(
    *,
    offering,
    items,
):
    offering = (
        Offering.objects
        .select_for_update()
        .get(pk=offering.pk)
    )

    media_items = list(
        OfferingMedia.objects
        .select_for_update()
        .filter(
            offering=offering
        )
    )

    media_by_id = {
        str(media.id): media
        for media in media_items
    }

    for item in items:
        media_id = str(
            item["id"]
        )

        if media_id not in media_by_id:
            raise ValueError(
                (
                    "One or more media items "
                    "do not belong to this offering."
                )
            )

        media_by_id[
            media_id
        ].sort_order = item[
            "sort_order"
        ]

    OfferingMedia.objects.bulk_update(
        media_items,
        [
            "sort_order",
        ],
    )

    return (
        OfferingMedia.objects
        .filter(
            offering=offering
        )
        .order_by(
            "sort_order",
            "created_at",
        )
    )