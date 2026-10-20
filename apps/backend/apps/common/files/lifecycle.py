from django.db import transaction


def delete_storage_name_after_commit(
    *,
    storage,
    name,
):
    """
    Delete an object only after the surrounding database
    transaction commits successfully.

    This prevents storage deletion when a DB transaction
    later rolls back.
    """

    if (
        storage is None
        or not name
    ):
        return

    transaction.on_commit(
        lambda: storage.delete(
            name
        ),
        robust=True,
    )


def delete_file_after_commit(
    *,
    file,
):
    """
    Schedule deletion of a Django FieldFile after commit.

    Storage and name are copied now because the model
    instance may no longer exist when the callback runs.
    """

    if (
        file is None
        or not getattr(
            file,
            "name",
            None,
        )
    ):
        return

    delete_storage_name_after_commit(
        storage=file.storage,
        name=file.name,
    )