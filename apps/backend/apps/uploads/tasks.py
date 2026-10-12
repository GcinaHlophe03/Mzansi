from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from apps.common.files.lifecycle import (
    delete_storage_name_after_commit,
)
from apps.common.files.malware import (
    MalwareDetectedError,
    MalwareScanError,
    MalwareScannerUnavailable,
    scan_upload_for_malware,
)
from apps.common.files.storage import (
    private_storage,
    quarantine_storage,
)
from apps.uploads.models import QuarantinedUpload


SCAN_LEASE_SECONDS = 300
MAX_RETRIES = 5


def _claim_upload(upload_id):
    """
    Atomically claim a PENDING/ERROR upload for scanning.

    A recently SCANNING row is assumed to belong to another worker.

    A stale SCANNING row can be reclaimed after the scan lease expires.
    """

    now = timezone.now()

    stale_before = now - timedelta(
        seconds=SCAN_LEASE_SECONDS
    )

    with transaction.atomic():
        upload = (
            QuarantinedUpload.objects
            .select_for_update()
            .get(pk=upload_id)
        )

        if upload.status in {
            QuarantinedUpload.Status.CLEAN,
            QuarantinedUpload.Status.INFECTED,
        }:
            return None

        if (
            upload.status
            == QuarantinedUpload.Status.SCANNING
            and upload.scan_started_at
            and upload.scan_started_at > stale_before
        ):
            return None

        upload.status = (
            QuarantinedUpload.Status.SCANNING
        )

        upload.scan_started_at = now
        upload.last_error = ""
        upload.attempt_count += 1

        upload.save(
            update_fields=[
                "status",
                "scan_started_at",
                "last_error",
                "attempt_count",
                "updated_at",
            ]
        )

    return upload


def _mark_error(
    *,
    upload_id,
    error,
):
    with transaction.atomic():
        upload = (
            QuarantinedUpload.objects
            .select_for_update()
            .get(pk=upload_id)
        )

        if upload.status in {
            QuarantinedUpload.Status.CLEAN,
            QuarantinedUpload.Status.INFECTED,
        }:
            return

        upload.status = (
            QuarantinedUpload.Status.ERROR
        )

        upload.last_error = str(error)[:4000]
        upload.scan_started_at = None

        upload.save(
            update_fields=[
                "status",
                "last_error",
                "scan_started_at",
                "updated_at",
            ]
        )


def _mark_infected(
    *,
    upload_id,
    threat_name,
):
    storage = quarantine_storage()

    with transaction.atomic():
        upload = (
            QuarantinedUpload.objects
            .select_for_update()
            .get(pk=upload_id)
        )

        upload.status = (
            QuarantinedUpload.Status.INFECTED
        )

        upload.threat_name = (
            str(threat_name)[:255]
        )

        upload.last_error = ""
        upload.scanned_at = timezone.now()
        upload.scan_started_at = None

        upload.save(
            update_fields=[
                "status",
                "threat_name",
                "last_error",
                "scanned_at",
                "scan_started_at",
                "updated_at",
            ]
        )

        delete_storage_name_after_commit(
            storage=storage,
            name=upload.quarantine_key,
        )


def _mark_clean(
    *,
    upload_id,
):
    storage = quarantine_storage()

    now = timezone.now()

    with transaction.atomic():
        upload = (
            QuarantinedUpload.objects
            .select_for_update()
            .get(pk=upload_id)
        )

        upload.status = (
            QuarantinedUpload.Status.CLEAN
        )

        upload.threat_name = ""
        upload.last_error = ""
        upload.scanned_at = now
        upload.promoted_at = now
        upload.scan_started_at = None

        upload.save(
            update_fields=[
                "status",
                "threat_name",
                "last_error",
                "scanned_at",
                "promoted_at",
                "scan_started_at",
                "updated_at",
            ]
        )

        delete_storage_name_after_commit(
            storage=storage,
            name=upload.quarantine_key,
        )


def _promote_to_private(upload):
    """
    Copy a clean quarantined object into trusted private storage.

    S3 has no true cross-bucket rename here, so promotion is:

        quarantine read
            ->
        private write
            ->
        database CLEAN commit
            ->
        quarantine delete after commit

    destination_key is deterministic, making retries idempotent.
    """

    quarantine = quarantine_storage()
    private = private_storage()

    destination_key = upload.destination_key

    if private.exists(destination_key):
        return False

    with quarantine.open(
        upload.quarantine_key,
        "rb",
    ) as source:
        saved_key = private.save(
            destination_key,
            source,
        )

    if saved_key != destination_key:
        private.delete(saved_key)

        raise RuntimeError(
            "Private storage changed the requested "
            "destination key unexpectedly."
        )

    return True


@shared_task(
    bind=True,
    name="apps.uploads.tasks.scan_quarantined_upload",
    max_retries=MAX_RETRIES,
)
def scan_quarantined_upload(
    self,
    upload_id,
):
    """
    Malware-scan one quarantined object.

    State flow:

        PENDING
           ↓
        SCANNING
           ├── CLEAN
           ├── INFECTED
           └── ERROR

    CLEAN is written only after successful promotion into trusted
    private storage.
    """

    upload = _claim_upload(upload_id)

    if upload is None:
        return {
            "upload_id": str(upload_id),
            "status": "IGNORED",
        }

    quarantine = quarantine_storage()

    try:
        if not quarantine.exists(
            upload.quarantine_key
        ):
            raise FileNotFoundError(
                "Quarantined object does not exist."
            )

        with quarantine.open(
            upload.quarantine_key,
            "rb",
        ) as file:
            scan_upload_for_malware(
                file,
                required=True,
            )

    except MalwareDetectedError as exc:
        _mark_infected(
            upload_id=upload.id,
            threat_name=str(exc),
        )

        return {
            "upload_id": str(upload.id),
            "status": (
                QuarantinedUpload.Status.INFECTED
            ),
        }

    except (
        MalwareScannerUnavailable,
        MalwareScanError,
    ) as exc:
        _mark_error(
            upload_id=upload.id,
            error=exc,
        )

        countdown = min(
            30 * (2 ** self.request.retries),
            900,
        )

        raise self.retry(
            exc=exc,
            countdown=countdown,
        )

    except Exception as exc:
        _mark_error(
            upload_id=upload.id,
            error=exc,
        )

        countdown = min(
            30 * (2 ** self.request.retries),
            900,
        )

        raise self.retry(
            exc=exc,
            countdown=countdown,
        )

    private = private_storage()
    created_private_object = False

    try:
        created_private_object = (
            _promote_to_private(upload)
        )

        _mark_clean(
            upload_id=upload.id,
        )

    except Exception as exc:
        # If this task created a new trusted object but failed before
        # committing CLEAN state, compensate it. A later retry can
        # safely promote again.
        if created_private_object:
            private.delete(
                upload.destination_key
            )

        _mark_error(
            upload_id=upload.id,
            error=exc,
        )

        countdown = min(
            30 * (2 ** self.request.retries),
            900,
        )

        raise self.retry(
            exc=exc,
            countdown=countdown,
        )

    return {
        "upload_id": str(upload.id),
        "status": QuarantinedUpload.Status.CLEAN,
        "destination_key": upload.destination_key,
    }