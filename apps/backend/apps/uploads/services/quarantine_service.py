import hashlib
from pathlib import Path, PurePosixPath
from uuid import uuid4

from django.db import transaction
from django.utils.text import slugify

from apps.common.files.storage import quarantine_storage
from apps.uploads.models import QuarantinedUpload


HASH_CHUNK_SIZE = 1024 * 1024


def _validate_destination_key(
    destination_key,
):
    """
    Validate a server-generated private-storage key.

    Keys must use one canonical relative POSIX path form.
    Backslashes are forbidden so Windows-style traversal
    cannot bypass PurePosixPath validation.
    """

    if not isinstance(
        destination_key,
        str,
    ):
        raise ValueError(
            "Destination key must be a string."
        )

    if not destination_key:
        raise ValueError(
            "Destination key cannot be empty."
        )

    if len(destination_key) > 1024:
        raise ValueError(
            (
                "Destination key exceeds the "
                "maximum length."
            )
        )

    if "\\" in destination_key:
        raise ValueError(
            (
                "Destination key must use "
                "POSIX '/' separators."
            )
        )

    if any(
        ord(character) < 32
        or ord(character) == 127
        for character in destination_key
    ):
        raise ValueError(
            (
                "Destination key contains "
                "invalid control characters."
            )
        )

    if (
        destination_key.startswith("/")
        or destination_key.endswith("/")
    ):
        raise ValueError(
            (
                "Destination key must be a "
                "relative object key."
            )
        )

    raw_parts = destination_key.split("/")

    if any(
        part in {
            "",
            ".",
            "..",
        }
        for part in raw_parts
    ):
        raise ValueError(
            (
                "Destination key contains "
                "an unsafe path segment."
            )
        )

    path = PurePosixPath(
        destination_key
    )

    if path.is_absolute():
        raise ValueError(
            (
                "Destination key must be "
                "relative."
            )
        )

    canonical = str(path)

    if canonical != destination_key:
        raise ValueError(
            (
                "Destination key is not in "
                "canonical POSIX form."
            )
        )

    return canonical

def _hash_and_measure(file) -> tuple[str, int]:
    """
    Calculate SHA-256 and actual byte length while preserving the
    caller's current stream position.
    """

    original_position = None

    try:
        original_position = file.tell()
    except (AttributeError, OSError):
        pass

    digest = hashlib.sha256()
    total = 0

    try:
        file.seek(0)

        while True:
            chunk = file.read(HASH_CHUNK_SIZE)

            if not chunk:
                break

            digest.update(chunk)
            total += len(chunk)

    finally:
        try:
            if original_position is None:
                file.seek(0)
            else:
                file.seek(original_position)
        except (AttributeError, OSError):
            pass

    return digest.hexdigest(), total


def _enqueue_scan(upload_id: str) -> None:
    """
    Import lazily to avoid a services/tasks circular import.
    """

    from apps.uploads.tasks import scan_quarantined_upload

    scan_quarantined_upload.delay(upload_id)


def stage_quarantined_upload(
    *,
    file,
    purpose: str,
    destination_key: str,
    created_by=None,
    enqueue_scan: bool = True,
) -> QuarantinedUpload:
    """
    Store an already structurally-validated file in quarantine.

    This function does NOT declare the file safe.

    Flow:
        caller validation
            ->
        quarantine storage
            ->
        QuarantinedUpload(PENDING)
            ->
        Celery malware scan

    If the database write fails, the quarantine object is compensated
    immediately.

    The Celery task is dispatched only after the database transaction
    commits successfully.
    """

    purpose = (purpose or "").strip()

    if not purpose:
        raise ValueError(
            "Upload purpose is required."
        )

    destination_key = _validate_destination_key(
        destination_key
    )

    original_filename = Path(
        str(
            getattr(
                file,
                "name",
                "upload.bin",
            )
        )
    ).name

    mime_type = str(
        getattr(
            file,
            "content_type",
            "",
        )
        or ""
    )

    checksum_sha256, size_bytes = _hash_and_measure(
        file
    )

    upload_id = uuid4()

    purpose_slug = slugify(purpose)

    if not purpose_slug:
        purpose_slug = "upload"

    suffix = Path(
        original_filename
    ).suffix.lower()

    # Do not allow an attacker-controlled filename to create a huge
    # or strange extension component.
    if len(suffix) > 16:
        suffix = ""

    quarantine_key = (
        f"quarantine/"
        f"{purpose_slug}/"
        f"{upload_id}"
        f"{suffix}"
    )

    storage = quarantine_storage()

    try:
        file.seek(0)
    except (AttributeError, OSError):
        pass

    saved_key = storage.save(
        quarantine_key,
        file,
    )

    if saved_key != quarantine_key:
        storage.delete(saved_key)

        raise RuntimeError(
            "Quarantine storage changed the requested "
            "object key unexpectedly."
        )

    try:
        with transaction.atomic():
            upload = QuarantinedUpload.objects.create(
                id=upload_id,
                purpose=purpose,
                status=(
                    QuarantinedUpload.Status.PENDING
                ),
                quarantine_key=saved_key,
                destination_key=destination_key,
                original_filename=original_filename,
                mime_type=mime_type,
                size_bytes=size_bytes,
                checksum_sha256=checksum_sha256,
                created_by=created_by,
            )

            if enqueue_scan:
                transaction.on_commit(
                    lambda upload_id=str(upload.id): (
                        _enqueue_scan(upload_id)
                    ),
                    robust=True,
                )

    except Exception:
        storage.delete(saved_key)
        raise

    return upload