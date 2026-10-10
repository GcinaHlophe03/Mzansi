from django.db import (
    transaction,
)


def delete_file_after_commit(
    *,
    file,
):
    """
    Delete an object only after the database transaction
    that removed/replaced its reference commits.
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

    storage = file.storage
    name = file.name

    transaction.on_commit(
        lambda: storage.delete(
            name
        )
    )