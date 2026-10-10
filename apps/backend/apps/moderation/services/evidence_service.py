import hashlib
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.api.permissions import (
    ORDER_MANAGEMENT_ROLES,
    user_has_vendor_role,
)
from apps.common.files.private import (
    private_download_url,
)
from apps.common.files.validators import (
    validate_private_attachment,
)
from apps.moderation.models import (
    Dispute,
    DisputeEvidence,
    Report,
    ReportEvidence,
)


DEFAULT_RETENTION_DAYS = 365


ACTIVE_DISPUTE_STATUSES = {
    Dispute.Status.OPEN,
    Dispute.Status.VENDOR_RESPONSE,
    Dispute.Status.UNDER_REVIEW,
}


ACTIVE_REPORT_STATUSES = {
    Report.Status.OPEN,
    Report.Status.UNDER_REVIEW,
}


def _safe_filename(filename):
    return (
        Path(
            filename or "evidence"
        )
        .name[:255]
    )


def _checksum(file):
    digest = hashlib.sha256()

    try:
        file.seek(0)

        if hasattr(
            file,
            "chunks",
        ):
            for chunk in file.chunks():
                digest.update(chunk)

        else:
            while True:
                chunk = file.read(
                    1024 * 1024
                )

                if not chunk:
                    break

                digest.update(chunk)

    finally:
        try:
            file.seek(0)
        except (
            AttributeError,
            OSError,
        ):
            pass

    return digest.hexdigest()


def _retention_until():
    days = int(
        getattr(
            settings,
            (
                "MODERATION_EVIDENCE_"
                "RETENTION_DAYS"
            ),
            DEFAULT_RETENTION_DAYS,
        )
    )

    if days <= 0:
        raise ValueError(
            (
                "Moderation evidence retention "
                "must be greater than zero days."
            )
        )

    return (
        timezone.now()
        + timedelta(days=days)
    )


def _is_ops_user(user):
    return bool(
        user
        and user.is_authenticated
        and (
            user.is_staff
            or user.is_superuser
        )
    )


def user_can_access_dispute(
    *,
    dispute,
    user,
):
    if (
        dispute.customer_id
        == user.id
    ):
        return True

    if _is_ops_user(
        user
    ):
        return True

    return user_has_vendor_role(
        user=user,
        vendor_id=dispute.vendor_id,
        roles=(
            ORDER_MANAGEMENT_ROLES
        ),
    )


def upload_dispute_evidence(
    *,
    dispute,
    user,
    description="",
    file=None,
    visibility=(
        DisputeEvidence
        .Visibility
        .PARTIES
    ),
):
    if (
        not file
        and not description.strip()
    ):
        raise ValueError(
            (
                "Evidence must include a file "
                "or a description."
            )
        )

    if file:
        validate_private_attachment(
            file
        )

    evidence = None

    try:
        with transaction.atomic():
            dispute = (
                Dispute.objects
                .select_for_update()
                .get(
                    pk=dispute.pk
                )
            )

            if not user_can_access_dispute(
                dispute=dispute,
                user=user,
            ):
                raise PermissionError(
                    (
                        "You do not have permission "
                        "to submit evidence to this "
                        "dispute."
                    )
                )

            if (
                dispute.status
                not in ACTIVE_DISPUTE_STATUSES
            ):
                raise ValueError(
                    (
                        "Evidence cannot be added "
                        "after the dispute has been "
                        "resolved or closed."
                    )
                )

            if (
                visibility
                ==
                DisputeEvidence
                .Visibility
                .OPS_ONLY
                and not _is_ops_user(user)
            ):
                raise PermissionError(
                    (
                        "Only marketplace operations "
                        "may create operations-only "
                        "evidence."
                    )
                )

            evidence = (
                DisputeEvidence(
                    dispute=dispute,
                    submitted_by=user,
                    description=description,
                    visibility=visibility,
                    retention_until=(
                        _retention_until()
                    ),
                )
            )

            if file:
                evidence.original_filename = (
                    _safe_filename(
                        file.name
                    )
                )

                evidence.mime_type = (
                    getattr(
                        file,
                        "content_type",
                        "",
                    )
                    or ""
                )

                evidence.file_size_bytes = (
                    getattr(
                        file,
                        "size",
                        None,
                    )
                )

                evidence.checksum_sha256 = (
                    _checksum(file)
                )

                evidence.file = file

            evidence.full_clean()
            evidence.save()

        return evidence

    except Exception:
        if evidence is not None:
            field_file = (
                evidence.file
            )

            if (
                field_file
                and getattr(
                    field_file,
                    "_committed",
                    False,
                )
                and field_file.name
            ):
                try:
                    (
                        field_file
                        .storage
                        .delete(
                            field_file.name
                        )
                    )
                except Exception:
                    pass

        raise


def dispute_evidence_download_url(
    *,
    evidence,
    user,
    expires=300,
):
    evidence = (
        DisputeEvidence.objects
        .select_related(
            "dispute",
        )
        .get(
            pk=evidence.pk
        )
    )

    if not user_can_access_dispute(
        dispute=evidence.dispute,
        user=user,
    ):
        raise PermissionError(
            (
                "You do not have permission "
                "to access this evidence."
            )
        )

    if (
        evidence.visibility
        ==
        DisputeEvidence
        .Visibility
        .OPS_ONLY
        and not _is_ops_user(user)
    ):
        raise PermissionError(
            (
                "This evidence is restricted "
                "to marketplace operations."
            )
        )

    if not evidence.file:
        raise ValueError(
            (
                "This evidence item does "
                "not contain a file."
            )
        )

    return private_download_url(
        file=evidence.file,
        expires=expires,
    )


def upload_report_evidence(
    *,
    report,
    user,
    description="",
    file=None,
):
    if (
        not file
        and not description.strip()
    ):
        raise ValueError(
            (
                "Evidence must include a file "
                "or a description."
            )
        )

    if file:
        validate_private_attachment(
            file
        )

    evidence = None

    try:
        with transaction.atomic():
            report = (
                Report.objects
                .select_for_update()
                .get(
                    pk=report.pk
                )
            )

            allowed = (
                report.reporter_id
                == user.id
                or _is_ops_user(user)
            )

            if not allowed:
                raise PermissionError(
                    (
                        "You do not have permission "
                        "to add evidence to this "
                        "report."
                    )
                )

            if (
                report.status
                not in ACTIVE_REPORT_STATUSES
            ):
                raise ValueError(
                    (
                        "Evidence cannot be added "
                        "after this report has been "
                        "resolved or dismissed."
                    )
                )

            evidence = (
                ReportEvidence(
                    report=report,
                    submitted_by=user,
                    description=description,
                    retention_until=(
                        _retention_until()
                    ),
                )
            )

            if file:
                evidence.original_filename = (
                    _safe_filename(
                        file.name
                    )
                )

                evidence.mime_type = (
                    getattr(
                        file,
                        "content_type",
                        "",
                    )
                    or ""
                )

                evidence.file_size_bytes = (
                    getattr(
                        file,
                        "size",
                        None,
                    )
                )

                evidence.checksum_sha256 = (
                    _checksum(file)
                )

                evidence.file = file

            evidence.full_clean()
            evidence.save()

        return evidence

    except Exception:
        if evidence is not None:
            field_file = evidence.file

            if (
                field_file
                and getattr(
                    field_file,
                    "_committed",
                    False,
                )
                and field_file.name
            ):
                try:
                    (
                        field_file
                        .storage
                        .delete(
                            field_file.name
                        )
                    )
                except Exception:
                    pass

        raise


def report_evidence_download_url(
    *,
    evidence,
    user,
    expires=300,
):
    evidence = (
        ReportEvidence.objects
        .select_related(
            "report",
        )
        .get(
            pk=evidence.pk
        )
    )

    allowed = (
        evidence.report.reporter_id
        == user.id
        or _is_ops_user(user)
    )

    if not allowed:
        raise PermissionError(
            (
                "You do not have permission "
                "to access this report evidence."
            )
        )

    if not evidence.file:
        raise ValueError(
            (
                "This evidence item does "
                "not contain a file."
            )
        )

    return private_download_url(
        file=evidence.file,
        expires=expires,
    )