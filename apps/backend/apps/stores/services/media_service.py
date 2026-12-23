from django.db import transaction

from apps.common.files.validators import (
    validate_public_image,
)
from apps.stores.models import Store


STORE_IMAGE_FIELDS = {
    "logo",
    "banner",
}


@transaction.atomic
def replace_store_image(
    *,
    store,
    field_name,
    file,
):
    if field_name not in STORE_IMAGE_FIELDS:
        raise ValueError(
            "Invalid store image field."
        )

    validate_public_image(
        file
    )

    store = (
        Store.objects
        .select_for_update()
        .get(pk=store.pk)
    )

    current_file = getattr(
        store,
        field_name,
    )

    old_name = (
        current_file.name
        if current_file
        else None
    )

    storage = (
        store
        ._meta
        .get_field(field_name)
        .storage
    )

    setattr(
        store,
        field_name,
        file,
    )

    store.save(
        update_fields=[
            field_name,
            "updated_at",
        ]
    )

    new_file = getattr(
        store,
        field_name,
    )

    new_name = (
        new_file.name
        if new_file
        else None
    )

    if (
        old_name
        and old_name != new_name
    ):
        transaction.on_commit(
            lambda: storage.delete(
                old_name
            ),
            robust=True,
        )

    return store


@transaction.atomic
def delete_store_image(
    *,
    store,
    field_name,
):
    if field_name not in STORE_IMAGE_FIELDS:
        raise ValueError(
            "Invalid store image field."
        )

    store = (
        Store.objects
        .select_for_update()
        .get(pk=store.pk)
    )

    current_file = getattr(
        store,
        field_name,
    )

    if not current_file:
        return store

    file_name = current_file.name
    storage = current_file.storage

    setattr(
        store,
        field_name,
        None,
    )

    store.save(
        update_fields=[
            field_name,
            "updated_at",
        ]
    )

    if file_name:
        transaction.on_commit(
            lambda: storage.delete(
                file_name
            ),
            robust=True,
        )

    return store