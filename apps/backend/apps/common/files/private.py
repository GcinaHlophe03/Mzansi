from django.conf import settings
from django.core.files.storage import (
    storages,
)

from pathlib import PurePosixPath


MAX_SIGNED_URL_SECONDS = 3600


def _private_storage():
    return storages["private"]


def _signed_url_lifetime(
    expires,
):
    if expires is None:
        expires = getattr(
            settings,
            "S3_PRIVATE_URL_EXPIRE",
            300,
        )

    expires = int(
        expires
    )

    if expires <= 0:
        raise ValueError(
            (
                "Signed URL expiry must "
                "be greater than zero."
            )
        )

    if (
        expires
        > MAX_SIGNED_URL_SECONDS
    ):
        raise ValueError(
            (
                "Signed private URLs may not "
                "exceed one hour."
            )
        )

    return expires


def private_download_url(
    *,
    file,
    expires=None,
):
    """
    Generate a short-lived URL for a database-owned
    private FileField/FieldFile.

    Authorization MUST happen before calling this function.

    Views must never accept an arbitrary object key from
    the client and pass it here.
    """

    if (
        file is None
        or not getattr(
            file,
            "name",
            None,
        )
    ):
        raise ValueError(
            "Private file does not exist."
        )

    configured_storage = (
        _private_storage()
    )

    file_storage = (
        file.storage
    )

    expected_bucket = getattr(
        configured_storage,
        "bucket_name",
        None,
    )

    actual_bucket = getattr(
        file_storage,
        "bucket_name",
        None,
    )

    if (
        expected_bucket
        and actual_bucket
        and expected_bucket
        != actual_bucket
    ):
        raise ValueError(
            (
                "The requested file is not "
                "stored in private storage."
            )
        )

    lifetime = (
        _signed_url_lifetime(
            expires
        )
    )

    return file_storage.url(
        file.name,
        expire=lifetime,
    )

def private_storage_key_url(
    *,
    storage_key,
    expires=None,
):
    """
    Generate a signed URL for a trusted storage key
    already persisted by the application.

    Never pass raw request/user input here.
    """

    if not storage_key:
        raise ValueError(
            "Private storage key is required."
        )

    normalized = (
        str(storage_key)
        .replace("\\", "/")
        .lstrip("/")
    )

    parts = PurePosixPath(
        normalized
    ).parts

    if (
        not parts
        or ".." in parts
        or "." in parts
    ):
        raise ValueError(
            "Invalid private storage key."
        )

    lifetime = (
        _signed_url_lifetime(
            expires
        )
    )

    return _private_storage().url(
        normalized,
        expire=lifetime,
    )