import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import (
    PhoneOTPChallenge,
    SecurityEvent,
)


def _hash_code(
    code,
):
    return hmac.new(
        settings.SECRET_KEY.encode(
            "utf-8"
        ),
        code.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def create_phone_otp(
    *,
    user,
    phone_number,
):
    code = str(
        secrets.randbelow(
            900000
        )
        + 100000
    )

    challenge = (
        PhoneOTPChallenge.objects.create(
            user=user,
            phone_number=phone_number,
            code_hash=_hash_code(
                code
            ),
            expires_at=(
                timezone.now()
                + timedelta(
                    minutes=10
                )
            ),
        )
    )

    return (
        challenge,
        code,
    )


@transaction.atomic
def verify_phone_otp(
    *,
    challenge,
    code,
):
    challenge = (
        PhoneOTPChallenge.objects
        .select_for_update()
        .select_related("user")
        .get(
            pk=challenge.pk
        )
    )

    if challenge.verified_at:
        raise ValueError(
            "OTP has already been verified."
        )

    if (
        challenge.expires_at
        <= timezone.now()
    ):
        raise ValueError(
            "OTP has expired."
        )

    if (
        challenge.attempts
        >= challenge.max_attempts
    ):
        raise ValueError(
            "Maximum OTP attempts exceeded."
        )

    challenge.attempts += 1

    valid = hmac.compare_digest(
        challenge.code_hash,
        _hash_code(code),
    )

    if not valid:
        challenge.save(
            update_fields=[
                "attempts",
            ]
        )

        raise ValueError(
            "Incorrect OTP."
        )

    challenge.verified_at = (
        timezone.now()
    )

    challenge.save(
        update_fields=[
            "attempts",
            "verified_at",
        ]
    )

    user = challenge.user

    user.phone_number = (
        challenge.phone_number
    )

    user.phone_verified = True

    user.save(
        update_fields=[
            "phone_number",
            "phone_verified",
            "updated_at",
        ]
    )

    SecurityEvent.objects.create(
        user=user,
        event_type=(
            SecurityEvent
            .EventType
            .PHONE_VERIFIED
        ),
    )

    return user