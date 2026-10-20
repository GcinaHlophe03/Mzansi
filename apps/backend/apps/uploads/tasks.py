import hashlib
import uuid
from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.db.models import Q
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

RECONCILE_GRACE_SECONDS = 3600
RECONCILE_BATCH_SIZE = 500


def _claim_upload(upload_id):
    """
    Atomically claim an upload for scanning.

    Every successful claim receives a unique token.
    Only the worker holding that token may mutate the
    scan result.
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
            and upload.scan_started_at
            > stale_before
        ):
            return None

        upload.status = (
            QuarantinedUpload.Status.SCANNING
        )

        upload.scan_started_at = now
        upload.scan_token = uuid.uuid4()
        upload.last_error = ""
        upload.attempt_count += 1

        upload.save(
            update_fields=[
                "status",
                "scan_started_at",
                "scan_token",
                "last_error",
                "attempt_count",
                "updated_at",
            ]
        )

        return upload

def _mark_error(
    *,
    upload_id,
    scan_token,
    error,
):
    with transaction.atomic():
        upload = (
            QuarantinedUpload.objects
            .select_for_update()
            .get(pk=upload_id)
        )

        if (
            upload.status
            != QuarantinedUpload.Status.SCANNING
            or upload.scan_token
            != scan_token
        ):
            return False

        upload.status = (
            QuarantinedUpload.Status.ERROR
        )

        upload.last_error = str(error)[:4000]
        upload.scan_started_at = None
        upload.scan_token = None

        upload.save(
            update_fields=[
                "status",
                "last_error",
                "scan_started_at",
                "scan_token",
                "updated_at",
            ]
        )

        return True

def _mark_infected(
    *,
    upload_id,
    scan_token,
    threat_name,
):
    storage = quarantine_storage()

    with transaction.atomic():
        upload = (
            QuarantinedUpload.objects
            .select_for_update()
            .get(pk=upload_id)
        )

        if (
            upload.status
            != QuarantinedUpload.Status.SCANNING
            or upload.scan_token
            != scan_token
        ):
            return False

        upload.status = (
            QuarantinedUpload.Status.INFECTED
        )

        upload.threat_name = (
            str(threat_name)[:255]
        )

        upload.last_error = ""
        upload.scanned_at = timezone.now()
        upload.scan_started_at = None
        upload.scan_token = None

        upload.save(
            update_fields=[
                "status",
                "threat_name",
                "last_error",
                "scanned_at",
                "scan_started_at",
                "scan_token",
                "updated_at",
            ]
        )

        delete_storage_name_after_commit(
            storage=storage,
            name=upload.quarantine_key,
        )

        return True



def _storage_sha256(
    storage,
    object_key,
):
    """
    Calculate SHA-256 directly from a stored object.
    """

    digest = hashlib.sha256()

    with storage.open(
        object_key,
        "rb",
    ) as stored_file:
        if hasattr(
            stored_file,
            "chunks",
        ):
            for chunk in stored_file.chunks():
                digest.update(chunk)

        else:
            while True:
                chunk = stored_file.read(
                    1024 * 1024
                )

                if not chunk:
                    break

                digest.update(chunk)

    return digest.hexdigest()        

def _iter_storage_keys(
    storage,
    path="",
):
    """
    Recursively yield object keys from a storage backend.

    The quarantine bucket is dedicated to untrusted
    uploads, so every object in it is eligible for
    reconciliation.
    """

    directories, files = storage.listdir(
        path
    )

    for filename in files:
        if path:
            yield f"{path}/{filename}"
        else:
            yield filename

    for directory in directories:
        if path:
            child_path = (
                f"{path}/{directory}"
            )
        else:
            child_path = directory

        yield from _iter_storage_keys(
            storage,
            child_path,
        )


def _mark_missing_quarantine_object(
    *,
    upload_id,
):
    """
    Mark a non-terminal upload ERROR when its
    quarantine object has disappeared.

    Active workers retain ownership until their
    scan lease becomes stale.
    """

    storage = quarantine_storage()

    now = timezone.now()

    stale_before = now - timedelta(
        seconds=SCAN_LEASE_SECONDS
    )

    with transaction.atomic():
        try:
            upload = (
                QuarantinedUpload.objects
                .select_for_update()
                .get(pk=upload_id)
            )
        except QuarantinedUpload.DoesNotExist:
            return False

        if upload.status in {
            QuarantinedUpload.Status.CLEAN,
            QuarantinedUpload.Status.INFECTED,
        }:
            return False

        if (
            upload.status
            == QuarantinedUpload.Status.SCANNING
            and upload.scan_started_at
            and upload.scan_started_at
            > stale_before
        ):
            return False

        if storage.exists(
            upload.quarantine_key
        ):
            return False

        upload.status = (
            QuarantinedUpload.Status.ERROR
        )

        upload.last_error = (
            "The quarantined object is missing "
            "from storage."
        )

        upload.scan_started_at = None
        upload.scan_token = None

        upload.save(
            update_fields=[
                "status",
                "last_error",
                "scan_started_at",
                "scan_token",
                "updated_at",
            ]
        )

        return True

def _promote_to_private(upload):
    """
    Promote a clean quarantined object into private storage.

    If the deterministic destination already exists,
    it is trusted only when its checksum matches the
    quarantined upload.
    """

    quarantine = quarantine_storage()
    private = private_storage()

    destination_key = upload.destination_key

    if private.exists(destination_key):
        existing_checksum = (
            _storage_sha256(
                private,
                destination_key,
            )
        )

        if (
            existing_checksum
            != upload.checksum_sha256
        ):
            raise RuntimeError(
                (
                    "An object already exists at "
                    "the trusted destination, but "
                    "its checksum does not match "
                    "the quarantined upload."
                )
            )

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

  

def _promote_and_mark_clean(
    *,
    upload_id,
    scan_token,
):
    """
    Promote and finalize CLEAN while holding the row lock.

    This prevents a worker whose lease has been reclaimed
    from writing into trusted storage.
    """

    quarantine = quarantine_storage()
    private = private_storage()

    created_private_object = False

    try:
        with transaction.atomic():
            upload = (
                QuarantinedUpload.objects
                .select_for_update()
                .get(pk=upload_id)
            )

            if (
                upload.status
                != QuarantinedUpload.Status.SCANNING
                or upload.scan_token
                != scan_token
            ):
                return False

            created_private_object = (
                _promote_to_private(upload)
            )

            now = timezone.now()

            upload.status = (
                QuarantinedUpload.Status.CLEAN
            )

            upload.threat_name = ""
            upload.last_error = ""
            upload.scanned_at = now
            upload.promoted_at = now
            upload.scan_started_at = None
            upload.scan_token = None

            upload.save(
                update_fields=[
                    "status",
                    "threat_name",
                    "last_error",
                    "scanned_at",
                    "promoted_at",
                    "scan_started_at",
                    "scan_token",
                    "updated_at",
                ]
            )

            delete_storage_name_after_commit(
                storage=quarantine,
                name=upload.quarantine_key,
            )

        return True

    except Exception:
        if created_private_object:
            try:
                private.delete(
                    upload.destination_key
                )
            except Exception:
                pass

        raise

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

    Only the current scan-token owner may transition
    the upload or promote it to trusted storage.
    """

    upload = _claim_upload(upload_id)

    if upload is None:
        return {
            "upload_id": str(upload_id),
            "status": "IGNORED",
        }

    scan_token = upload.scan_token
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
        updated = _mark_infected(
            upload_id=upload.id,
            scan_token=scan_token,
            threat_name=(
                getattr(
                    exc,
                    "threat",
                    "",
                )
                or ""
            ),
        )

        if not updated:
            return {
                "upload_id": str(upload.id),
                "status": "STALE",
            }

        return {
            "upload_id": str(upload.id),
            "status": (
                QuarantinedUpload
                .Status
                .INFECTED
            ),
        }

    except (
        MalwareScanError,
        MalwareScannerUnavailable,
        OSError,
    ) as exc:
        updated = _mark_error(
            upload_id=upload.id,
            scan_token=scan_token,
            error=exc,
        )

        if not updated:
            return {
                "upload_id": str(upload.id),
                "status": "STALE",
            }

        countdown = min(
            30 * (2 ** self.request.retries),
            900,
        )

        raise self.retry(
            exc=exc,
            countdown=countdown,
        )

    try:
        updated = (
            _promote_and_mark_clean(
                upload_id=upload.id,
                scan_token=scan_token,
            )
        )

        if not updated:
            return {
                "upload_id": str(upload.id),
                "status": "STALE",
            }

    except Exception as exc:
        updated = _mark_error(
            upload_id=upload.id,
            scan_token=scan_token,
            error=exc,
        )

        if not updated:
            return {
                "upload_id": str(upload.id),
                "status": "STALE",
            }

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

@shared_task(
    name=(
        "apps.uploads.tasks."
        "reconcile_quarantined_uploads"
    )
)
def reconcile_quarantined_uploads():
    """
    Repair quarantine storage/database drift.

    Handles:

    1. DB row exists but object is missing.
    2. PENDING upload survived without a queued task.
    3. Terminal upload still has a quarantine object.
    4. Storage object exists with no DB owner.

    QuarantinedUpload rows are intentionally retained.
    They may form part of evidence/security provenance.
    """

    storage = quarantine_storage()

    now = timezone.now()

    grace_before = now - timedelta(
        seconds=RECONCILE_GRACE_SECONDS
    )

    stale_before = now - timedelta(
        seconds=SCAN_LEASE_SECONDS
    )

    result = {
        "missing_objects_marked_error": 0,
        "pending_scans_requeued": 0,
        "terminal_objects_deleted": 0,
        "orphan_objects_deleted": 0,
    }

    # -------------------------------------------------
    # DB rows whose storage objects should still exist.
    # -------------------------------------------------

    candidate_ids = list(
        QuarantinedUpload.objects
        .filter(
            Q(
                status__in=[
                    QuarantinedUpload
                    .Status
                    .PENDING,
                    QuarantinedUpload
                    .Status
                    .ERROR,
                ],
                created_at__lte=grace_before,
            )
            |
            Q(
                status=(
                    QuarantinedUpload
                    .Status
                    .SCANNING
                ),
                scan_started_at__lte=(
                    stale_before
                ),
            )
        )
        .values_list(
            "id",
            flat=True,
        )[:RECONCILE_BATCH_SIZE]
    )

    for upload_id in candidate_ids:
        if _mark_missing_quarantine_object(
            upload_id=upload_id,
        ):
            result[
                "missing_objects_marked_error"
            ] += 1

    # -------------------------------------------------
    # Recover PENDING rows whose original on_commit
    # dispatch may have failed.
    #
    # Duplicate dispatch is safe because _claim_upload
    # provides exclusive scan ownership.
    # -------------------------------------------------

    pending_uploads = list(
        QuarantinedUpload.objects
        .filter(
            status=(
                QuarantinedUpload
                .Status
                .PENDING
            ),
            created_at__lte=grace_before,
        )
        .only(
            "id",
            "quarantine_key",
        )[:RECONCILE_BATCH_SIZE]
    )

    for upload in pending_uploads:
        if not storage.exists(
            upload.quarantine_key
        ):
            continue

        try:
            scan_quarantined_upload.delay(
                str(upload.id)
            )
        except Exception:
            continue

        result[
            "pending_scans_requeued"
        ] += 1

    # -------------------------------------------------
    # Terminal rows should no longer retain their
    # quarantine object.
    #
    # Keep the DB metadata itself for provenance.
    # -------------------------------------------------

    terminal_uploads = (
        QuarantinedUpload.objects
        .filter(
            status__in=[
                QuarantinedUpload
                .Status
                .CLEAN,
                QuarantinedUpload
                .Status
                .INFECTED,
            ]
        )
        .only(
            "id",
            "quarantine_key",
        )[:RECONCILE_BATCH_SIZE]
    )

    for upload in terminal_uploads:
        if not storage.exists(
            upload.quarantine_key
        ):
            continue

        try:
            storage.delete(
                upload.quarantine_key
            )
        except Exception:
            continue

        result[
            "terminal_objects_deleted"
        ] += 1

    # -------------------------------------------------
    # Find storage objects with no DB owner.
    #
    # This repairs the important outer-transaction
    # rollback case.
    # -------------------------------------------------

    known_keys = set(
        QuarantinedUpload.objects
        .values_list(
            "quarantine_key",
            flat=True,
        )
    )

    checked = 0

    for object_key in _iter_storage_keys(
        storage
    ):
        if checked >= RECONCILE_BATCH_SIZE:
            break

        checked += 1

        if object_key in known_keys:
            continue

        try:
            modified_at = (
                storage.get_modified_time(
                    object_key
                )
            )
        except Exception:
            # Fail closed: if age cannot be proven,
            # do not delete the object.
            continue

        if modified_at > grace_before:
            continue

        try:
            storage.delete(
                object_key
            )
        except Exception:
            continue

        result[
            "orphan_objects_deleted"
        ] += 1

    return result