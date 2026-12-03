import hashlib
import uuid
from datetime import timedelta

from celery import (
    chain,
    shared_task,
)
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


# -------------------------------------------------
# Terminal uploads whose malware scan finished but
# whose domain finalizer/marker was lost.
# -------------------------------------------------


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

WORKFLOW_FINALIZER_SUCCESS_STATUSES = {
    "CLEAN",
    "INFECTED",
    "DELETED",
    "DOMAIN_MISSING",
}


@shared_task(
    name=(
        "apps.uploads.tasks."
        "mark_quarantined_upload_workflow_finalized"
    )
)
def mark_quarantined_upload_workflow_finalized(
    finalizer_result,
    upload_id,
):
    """
    Record completion only when the domain finalizer
    itself reported a successful terminal result.
    """

    finalizer_status = None

    if isinstance(
        finalizer_result,
        dict,
    ):
        finalizer_status = (
            finalizer_result.get(
                "status"
            )
        )

    if (
        finalizer_status
        not in
        WORKFLOW_FINALIZER_SUCCESS_STATUSES
    ):
        return {
            "upload_id": str(
                upload_id
            ),
            "status": "NOT_FINALIZED",
            "finalizer_status": (
                finalizer_status
            ),
        }

    with transaction.atomic():
        try:
            upload = (
                QuarantinedUpload.objects
                .select_for_update()
                .get(
                    pk=upload_id
                )
            )

        except QuarantinedUpload.DoesNotExist:
            return {
                "upload_id": str(
                    upload_id
                ),
                "status": "MISSING",
            }

        if upload.status not in {
            QuarantinedUpload.Status.CLEAN,
            QuarantinedUpload.Status.INFECTED,
        }:
            return {
                "upload_id": str(
                    upload.id
                ),
                "status": "WAITING",
            }

        if (
            upload.workflow_finalized_at
            is None
        ):
            upload.workflow_finalized_at = (
                timezone.now()
            )

            upload.save(
                update_fields=[
                    "workflow_finalized_at",
                    "updated_at",
                ]
            )

    return {
        "upload_id": str(
            upload_id
        ),
        "status": "FINALIZED",
    }

@shared_task(
    name=(
        "apps.uploads.tasks."
        "cleanup_missing_upload_domain"
    )
)
def cleanup_missing_upload_domain(
    upload_id,
):
    """
    Cleanup storage when the domain row disappeared
    while the workflow was in flight.

    The QuarantinedUpload metadata row is retained.
    """

    try:
        upload = (
            QuarantinedUpload.objects
            .get(
                pk=upload_id
            )
        )

    except QuarantinedUpload.DoesNotExist:
        return {
            "upload_id": str(
                upload_id
            ),
            "status": "MISSING",
        }

    errors = []

    for (
        storage,
        object_key,
    ) in (
        (
            quarantine_storage(),
            upload.quarantine_key,
        ),
        (
            private_storage(),
            upload.destination_key,
        ),
    ):
        try:
            storage.delete(
                object_key
            )

        except Exception as exc:
            errors.append(
                str(exc)
            )

    if errors:
        return {
            "upload_id": str(
                upload.id
            ),
            "status": "CLEANUP_ERROR",
            "error": "; ".join(
                errors
            )[:4000],
        }

    return {
        "upload_id": str(
            upload.id
        ),
        "status": "DOMAIN_MISSING",
    }


def _workflow_finalizer_signature(
    upload,
):
    """
    Resolve the domain finalizer belonging
    to an upload.

    Imports are local to avoid circular imports.
    """

    upload_id = str(
        upload.id
    )

    if (
        upload.purpose
        == "vendor_verification_document"
    ):
        from apps.vendor_onboarding.tasks import (
            finalize_verification_document_scan,
        )

        return (
            finalize_verification_document_scan
            .si(
                upload_id
            )
        )

    if upload.purpose in {
        "moderation_report_evidence",
        "moderation_dispute_evidence",
    }:
        from apps.moderation.tasks import (
            finalize_moderation_evidence_scan,
        )

        return (
            finalize_moderation_evidence_scan
            .si(
                upload_id
            )
        )

    if (
        upload.purpose
        == "quote_request_attachment"
    ):
        from apps.quotes.models import (
            QuoteRequestAttachment,
        )

        from apps.quotes.tasks import (
            finalize_quote_attachment_scan,
        )

        attachment = (
            QuoteRequestAttachment.objects
            .filter(
                quarantined_upload_id=(
                    upload.id
                )
            )
            .only(
                "id"
            )
            .first()
        )

        if attachment is None:
            return (
                cleanup_missing_upload_domain
                .si(
                    upload_id
                )
            )

        return (
            finalize_quote_attachment_scan
            .si(
                str(
                    attachment.id
                ),
                upload_id,
            )
        )

    if (
        upload.purpose
        == "rental_condition_evidence"
    ):
        from apps.rentals.models import (
            RentalConditionEvidence,
        )

        from apps.rentals.tasks import (
            finalize_rental_evidence_scan,
        )

        evidence = (
            RentalConditionEvidence.objects
            .filter(
                quarantined_upload_id=(
                    upload.id
                )
            )
            .only(
                "id"
            )
            .first()
        )

        if evidence is None:
            return (
                cleanup_missing_upload_domain
                .si(
                    upload_id
                )
            )

        return (
            finalize_rental_evidence_scan
            .si(
                str(
                    evidence.id
                ),
                upload_id,
            )
        )

    if (
        upload.purpose
        == "digital_asset"
    ):
        from apps.digital_goods.models import (
            DigitalAsset,
        )

        from apps.digital_goods.tasks import (
            finalize_digital_asset_scan,
        )

        asset = (
            DigitalAsset.objects
            .filter(
                quarantined_upload_id=(
                    upload.id
                )
            )
            .only(
                "id"
            )
            .first()
        )

        if asset is None:
            return (
                cleanup_missing_upload_domain
                .si(
                    upload_id
                )
            )

        return (
            finalize_digital_asset_scan
            .si(
                str(
                    asset.id
                ),
                upload_id,
            )
        )

    return None


def enqueue_quarantined_upload_workflow(
    *,
    upload_id,
    include_scan,
):
    """
    Rebuild and enqueue the complete upload workflow.

    include_scan=True:
        scan
        -> domain finalizer
        -> workflow marker

    include_scan=False:
        domain finalizer
        -> workflow marker
    """

    try:
        upload = (
            QuarantinedUpload.objects
            .get(
                pk=upload_id
            )
        )

    except QuarantinedUpload.DoesNotExist:
        return False

    # Never rerun a domain finalizer after the
    # workflow has already completed.
    #
    # This is especially important for digital
    # assets that may later have been intentionally
    # deactivated.
    if (
        upload.workflow_finalized_at
        is not None
    ):
        return False

    finalizer = (
        _workflow_finalizer_signature(
            upload
        )
    )

    if finalizer is None:
        return False

    upload_id = str(
        upload.id
    )

    marker = (
        mark_quarantined_upload_workflow_finalized
        .s(
            upload_id
        )
    )

    if include_scan:
        workflow = chain(
            scan_quarantined_upload.s(
                upload_id
            ),
            finalizer,
            marker,
        )

    else:
        workflow = chain(
            finalizer,
            marker,
        )

    workflow.delay()

    return True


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

    1. DB row exists but quarantine object
       disappeared.

    2. PENDING / ERROR / stale SCANNING upload
       survived without a working task.

    3. Malware scan completed but the domain
       finalizer/marker was lost.

    4. Terminal upload still has a quarantine
       object.

    5. Quarantine storage object exists without
       a corresponding DB record.

    QuarantinedUpload metadata is retained.
    """

    now = timezone.now()

    grace_before = (
        now
        - timedelta(
            seconds=(
                RECONCILE_GRACE_SECONDS
            )
        )
    )

    stale_scan_before = (
        now
        - timedelta(
            seconds=(
                SCAN_LEASE_SECONDS
            )
        )
    )

    quarantine = (
        quarantine_storage()
    )

    result = {
        "missing_objects_marked_error": 0,
        "pending_scans_requeued": 0,
        "terminal_workflows_requeued": 0,
        "terminal_objects_deleted": 0,
        "orphan_objects_deleted": 0,
    }

    # -------------------------------------------------
    # Recoverable non-terminal DB rows.
    # -------------------------------------------------

    candidate_ids = list(
        QuarantinedUpload.objects
        .filter(
            Q(
                status=(
                    QuarantinedUpload
                    .Status
                    .PENDING
                ),
                created_at__lte=(
                    grace_before
                ),
            )
            |
            Q(
                status=(
                    QuarantinedUpload
                    .Status
                    .ERROR
                ),
                updated_at__lte=(
                    grace_before
                ),
            )
            |
            Q(
                status=(
                    QuarantinedUpload
                    .Status
                    .SCANNING
                ),
                scan_started_at__isnull=False,
                scan_started_at__lte=(
                    stale_scan_before
                ),
            )
        )
        .order_by(
            "created_at"
        )
        .values_list(
            "id",
            flat=True,
        )[
            :RECONCILE_BATCH_SIZE
        ]
    )

    for upload_id in candidate_ids:
        try:
            upload = (
                QuarantinedUpload.objects
                .get(
                    pk=upload_id
                )
            )

        except QuarantinedUpload.DoesNotExist:
            continue

        if not quarantine.exists(
            upload.quarantine_key
        ):
            marked = (
                _mark_missing_quarantine_object(
                    upload_id=(
                        upload.id
                    )
                )
            )

            if marked:
                result[
                    "missing_objects_marked_error"
                ] += 1

            continue

        # Recognized domain workflows need the
        # scanner AND their domain finalizer.
        queued = (
            enqueue_quarantined_upload_workflow(
                upload_id=str(
                    upload.id
                ),
                include_scan=True,
            )
        )

        # Generic uploads with no registered domain
        # finalizer still need their scanner recovered.
        if not queued:
            scan_quarantined_upload.delay(
                str(
                    upload.id
                )
            )

            queued = True

        if queued:
            result[
                "pending_scans_requeued"
            ] += 1

    # -------------------------------------------------
    # Malware scan reached CLEAN / INFECTED, but the
    # domain finalizer or completion marker was lost.
    # -------------------------------------------------

    terminal_recovery_ids = list(
        QuarantinedUpload.objects
        .filter(
            status__in=[
                (
                    QuarantinedUpload
                    .Status
                    .CLEAN
                ),
                (
                    QuarantinedUpload
                    .Status
                    .INFECTED
                ),
            ],
            workflow_finalized_at__isnull=True,
            scanned_at__isnull=False,
            scanned_at__lte=(
                grace_before
            ),
        )
        .order_by(
            "scanned_at"
        )
        .values_list(
            "id",
            flat=True,
        )[
            :RECONCILE_BATCH_SIZE
        ]
    )

    for upload_id in (
        terminal_recovery_ids
    ):
        queued = (
            enqueue_quarantined_upload_workflow(
                upload_id=str(
                    upload_id
                ),
                include_scan=False,
            )
        )

        if queued:
            result[
                "terminal_workflows_requeued"
            ] += 1

    # -------------------------------------------------
    # Terminal rows should not retain quarantine data.
    #
    # DB metadata is intentionally retained.
    # -------------------------------------------------

    terminal_uploads = (
        QuarantinedUpload.objects
        .filter(
            status__in=[
                (
                    QuarantinedUpload
                    .Status
                    .CLEAN
                ),
                (
                    QuarantinedUpload
                    .Status
                    .INFECTED
                ),
            ]
        )
        .only(
            "id",
            "quarantine_key",
        )
        .order_by(
            "created_at"
        )[
            :RECONCILE_BATCH_SIZE
        ]
    )

    for upload in terminal_uploads:
        if not quarantine.exists(
            upload.quarantine_key
        ):
            continue

        quarantine.delete(
            upload.quarantine_key
        )

        result[
            "terminal_objects_deleted"
        ] += 1

    # -------------------------------------------------
    # Quarantine objects with no DB record.
    #
    # Only delete objects older than the grace window
    # so we do not race a transaction that has saved
    # storage but has not yet committed its DB row.
    # -------------------------------------------------

    known_keys = set(
        QuarantinedUpload.objects
        .values_list(
            "quarantine_key",
            flat=True,
        )
    )

    orphan_count = 0

    for object_key in (
        _iter_storage_keys(
            quarantine
        )
    ):
        if (
            orphan_count
            >= RECONCILE_BATCH_SIZE
        ):
            break

        if object_key in known_keys:
            continue

        try:
            modified_at = (
                quarantine
                .get_modified_time(
                    object_key
                )
            )

        except Exception:
            continue

        if modified_at > grace_before:
            continue

        quarantine.delete(
            object_key
        )

        orphan_count += 1

        result[
            "orphan_objects_deleted"
        ] += 1

    return result