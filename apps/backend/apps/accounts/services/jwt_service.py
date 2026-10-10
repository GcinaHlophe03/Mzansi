import uuid

import jwt

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import (
    RefreshTokenRecord,
    SecurityEvent,
)


class InvalidRefreshToken(Exception):
    pass


def create_access_token(
    *,
    user,
):
    now = timezone.now()

    payload = {
        "sub": str(user.id),
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(
            (
                now
                + settings.JWT_ACCESS_LIFETIME
            ).timestamp()
        ),
    }

    return jwt.encode(
        payload,
        settings.JWT_ACCESS_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


@transaction.atomic
def create_refresh_token(
    *,
    user,
    ip_address=None,
    user_agent="",
):
    now = timezone.now()

    expires_at = (
        now
        + settings.JWT_REFRESH_LIFETIME
    )

    record = (
        RefreshTokenRecord.objects.create(
            user=user,
            expires_at=expires_at,
            ip_address=ip_address,
            user_agent=user_agent[:500],
        )
    )

    payload = {
        "sub": str(user.id),
        "type": "refresh",
        "jti": str(record.jti),
        "iat": int(now.timestamp()),
        "exp": int(
            expires_at.timestamp()
        ),
    }

    return jwt.encode(
        payload,
        settings.JWT_REFRESH_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


def create_token_pair(
    *,
    user,
    ip_address=None,
    user_agent="",
):
    return {
        "access": create_access_token(
            user=user,
        ),
        "refresh": create_refresh_token(
            user=user,
            ip_address=ip_address,
            user_agent=user_agent,
        ),
    }


def decode_access_token(
    token,
):
    payload = jwt.decode(
        token,
        settings.JWT_ACCESS_SECRET,
        algorithms=[
            settings.JWT_ALGORITHM,
        ],
    )

    if payload.get("type") != "access":
        raise jwt.InvalidTokenError(
            "Token is not an access token."
        )

    return payload


def decode_refresh_token(
    token,
):
    payload = jwt.decode(
        token,
        settings.JWT_REFRESH_SECRET,
        algorithms=[
            settings.JWT_ALGORITHM,
        ],
    )

    if payload.get("type") != "refresh":
        raise InvalidRefreshToken(
            "Token is not a refresh token."
        )

    return payload


@transaction.atomic
def rotate_refresh_token(
    *,
    refresh_token,
    ip_address=None,
    user_agent="",
):
    try:
        payload = decode_refresh_token(
            refresh_token
        )

    except (
        jwt.PyJWTError,
        InvalidRefreshToken,
    ) as exc:
        raise InvalidRefreshToken(
            "Invalid refresh token."
        ) from exc

    try:
        record = (
            RefreshTokenRecord.objects
            .select_for_update()
            .select_related("user")
            .get(
                jti=payload["jti"]
            )
        )

    except (
        RefreshTokenRecord.DoesNotExist,
        KeyError,
    ) as exc:
        raise InvalidRefreshToken(
            "Refresh token was not found."
        ) from exc

    if not record.is_valid:
        raise InvalidRefreshToken(
            "Refresh token is expired or revoked."
        )

    user = record.user

    if not user.is_active:
        raise InvalidRefreshToken(
            "Account is inactive."
        )

    if (
        user.account_status
        != user.AccountStatus.ACTIVE
    ):
        raise InvalidRefreshToken(
            "Account cannot authenticate."
        )

    now = timezone.now()

    record.revoked_at = now
    record.last_used_at = now

    record.save(
        update_fields=[
            "revoked_at",
            "last_used_at",
        ]
    )

    tokens = create_token_pair(
        user=user,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    SecurityEvent.objects.create(
        user=user,
        event_type=(
            SecurityEvent
            .EventType
            .TOKEN_REFRESHED
        ),
        ip_address=ip_address,
        user_agent=user_agent[:500],
    )

    return tokens


@transaction.atomic
def revoke_refresh_token(
    *,
    refresh_token,
):
    try:
        payload = decode_refresh_token(
            refresh_token
        )

    except Exception:
        return

    RefreshTokenRecord.objects.filter(
        jti=payload.get("jti"),
        revoked_at__isnull=True,
    ).update(
        revoked_at=timezone.now()
    )


def revoke_all_user_refresh_tokens(
    *,
    user,
):
    RefreshTokenRecord.objects.filter(
        user=user,
        revoked_at__isnull=True,
    ).update(
        revoked_at=timezone.now()
    )