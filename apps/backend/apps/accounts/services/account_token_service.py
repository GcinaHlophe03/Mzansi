import hashlib
import secrets
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import (
    AccountActionToken,
)


def _hash_token(
    raw_token,
):
    return hashlib.sha256(
        raw_token.encode("utf-8")
    ).hexdigest()


def create_action_token(
    *,
    user,
    token_type,
    lifetime_minutes=60,
):
    raw_token = secrets.token_urlsafe(
        48
    )

    AccountActionToken.objects.create(
        user=user,
        token_type=token_type,
        token_hash=_hash_token(
            raw_token
        ),
        expires_at=(
            timezone.now()
            + timedelta(
                minutes=lifetime_minutes
            )
        ),
    )

    return raw_token


@transaction.atomic
def consume_action_token(
    *,
    raw_token,
    token_type,
):
    token_hash = _hash_token(
        raw_token
    )

    try:
        record = (
            AccountActionToken.objects
            .select_for_update()
            .select_related("user")
            .get(
                token_hash=token_hash,
                token_type=token_type,
            )
        )

    except AccountActionToken.DoesNotExist as exc:
        raise ValueError(
            "Invalid token."
        ) from exc

    if record.used_at:
        raise ValueError(
            "Token has already been used."
        )

    if (
        record.expires_at
        <= timezone.now()
    ):
        raise ValueError(
            "Token has expired."
        )

    record.used_at = timezone.now()

    record.save(
        update_fields=[
            "used_at",
        ]
    )

    return record.user