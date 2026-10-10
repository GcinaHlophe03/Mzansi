from datetime import timedelta

from celery import shared_task

from django.conf import settings
from django.core.mail import send_mail
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import (
    AccountActionToken,
    PhoneOTPChallenge,
    RefreshTokenRecord,
    User,
)
from apps.accounts.services.account_token_service import (
    create_action_token,
)


@shared_task(
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    retry_kwargs={
        "max_retries": 3,
    },
)
def send_email_verification(
    user_id,
):
    try:
        user = User.objects.get(
            pk=user_id
        )

    except User.DoesNotExist:
        return {
            "sent": False,
            "reason": "user_not_found",
        }

    if user.email_verified:
        return {
            "sent": False,
            "reason": "already_verified",
        }

    raw_token = create_action_token(
        user=user,
        token_type=(
            AccountActionToken
            .TokenType
            .VERIFY_EMAIL
        ),
        lifetime_minutes=1440,
    )

    verification_url = (
        f"{settings.WEB_URL}"
        "/verify-email"
        f"?token={raw_token}"
    )

    send_mail(
        subject=(
            "Verify your Mzansi "
            "Marketplace account"
        ),
        message=(
            "Welcome to Mzansi Marketplace.\n\n"
            "Please verify your email address "
            "using the link below:\n\n"
            f"{verification_url}\n\n"
            "This link expires in 24 hours.\n\n"
            "If you did not create this account, "
            "you can ignore this email."
        ),
        from_email=(
            settings.DEFAULT_FROM_EMAIL
        ),
        recipient_list=[
            user.email,
        ],
        fail_silently=False,
    )

    return {
        "sent": True,
        "user_id": str(user.id),
        "type": "email_verification",
    }


@shared_task(
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    retry_kwargs={
        "max_retries": 3,
    },
)
def send_password_reset_email(
    user_id,
):
    try:
        user = User.objects.get(
            pk=user_id
        )

    except User.DoesNotExist:
        return {
            "sent": False,
            "reason": "user_not_found",
        }

    if not user.is_active:
        return {
            "sent": False,
            "reason": "inactive_account",
        }

    raw_token = create_action_token(
        user=user,
        token_type=(
            AccountActionToken
            .TokenType
            .PASSWORD_RESET
        ),
        lifetime_minutes=60,
    )

    reset_url = (
        f"{settings.WEB_URL}"
        "/reset-password"
        f"?token={raw_token}"
    )

    send_mail(
        subject=(
            "Reset your Mzansi "
            "Marketplace password"
        ),
        message=(
            "A password reset was requested "
            "for your Mzansi Marketplace "
            "account.\n\n"
            "Use the link below to choose "
            "a new password:\n\n"
            f"{reset_url}\n\n"
            "This link expires in 60 minutes.\n\n"
            "If you did not request this reset, "
            "you can ignore this email."
        ),
        from_email=(
            settings.DEFAULT_FROM_EMAIL
        ),
        recipient_list=[
            user.email,
        ],
        fail_silently=False,
    )

    return {
        "sent": True,
        "user_id": str(user.id),
        "type": "password_reset",
    }


@shared_task
def cleanup_expired_security_tokens():
    """
    Remove old transient authentication records.

    SecurityEvent is deliberately NOT deleted here.
    It is an audit record, not a temporary token.
    """

    now = timezone.now()

    short_retention_cutoff = (
        now - timedelta(days=7)
    )

    refresh_retention_cutoff = (
        now - timedelta(days=30)
    )

    action_deleted, _ = (
        AccountActionToken.objects
        .filter(
            Q(
                expires_at__lt=(
                    short_retention_cutoff
                )
            )
            |
            Q(
                used_at__lt=(
                    short_retention_cutoff
                )
            )
        )
        .delete()
    )

    otp_deleted, _ = (
        PhoneOTPChallenge.objects
        .filter(
            Q(
                expires_at__lt=(
                    short_retention_cutoff
                )
            )
            |
            Q(
                verified_at__lt=(
                    short_retention_cutoff
                )
            )
        )
        .delete()
    )

    refresh_deleted, _ = (
        RefreshTokenRecord.objects
        .filter(
            Q(
                expires_at__lt=(
                    refresh_retention_cutoff
                )
            )
            |
            Q(
                revoked_at__lt=(
                    refresh_retention_cutoff
                )
            )
        )
        .delete()
    )

    return {
        "action_tokens_deleted": (
            action_deleted
        ),
        "otp_challenges_deleted": (
            otp_deleted
        ),
        "refresh_tokens_deleted": (
            refresh_deleted
        ),
    }