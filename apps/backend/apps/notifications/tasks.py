from celery import shared_task

from django.core.mail import send_mail
from django.conf import settings
from django.db import transaction

from apps.notifications.models import (
    NotificationDelivery,
)


@shared_task(
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    retry_kwargs={
        "max_retries": 3,
    },
)
@transaction.atomic
def deliver_notification(
    delivery_id,
):
    """
    Deliver a single NotificationDelivery.

    The Notification row remains the canonical in-app
    record. This task handles external channels.
    """

    try:
        delivery = (
            NotificationDelivery.objects
            .select_related(
                "notification",
                "notification__user",
            )
            .select_for_update(of=("self",))
            .get(
                pk=delivery_id
            )
        )

    except NotificationDelivery.DoesNotExist:
        return {
            "delivered": False,
            "reason": "delivery_not_found",
        }

    # Celery retries or duplicate queue messages must not
    # send an already-completed notification twice.
    if delivery.status == "SENT":
        return {
            "delivered": False,
            "reason": "already_sent",
        }

    notification = delivery.notification
    user = notification.user

    channel = str(
        delivery.channel
    ).upper()

    if channel == "EMAIL":
        if not user.email:
            return {
                "delivered": False,
                "reason": "missing_email",
            }

        send_mail(
            subject=notification.title,
            message=notification.body,
            from_email=(
                settings.DEFAULT_FROM_EMAIL
            ),
            recipient_list=[
                user.email,
            ],
            fail_silently=False,
        )

        delivery.status = "SENT"
        delivery.save(
            update_fields=[
                "status",
            ]
        )

        return {
            "delivered": True,
            "channel": "EMAIL",
            "delivery_id": str(
                delivery.id
            ),
        }

    if channel == "SMS":
        # Stage 39/provider integration will attach the
        # real South African SMS provider here.
        return {
            "delivered": False,
            "channel": "SMS",
            "reason": (
                "sms_provider_not_configured"
            ),
        }

    if channel == "PUSH":
        # Expo/FCM/APNs integration will be connected
        # when the mobile notification provider exists.
        return {
            "delivered": False,
            "channel": "PUSH",
            "reason": (
                "push_provider_not_configured"
            ),
        }

    return {
        "delivered": False,
        "reason": "unsupported_channel",
        "channel": channel,
    }


@shared_task
def queue_notification_deliveries(
    notification_id,
):
    """
    Queue every pending delivery belonging to a
    notification.

    This task fans one notification out into its
    configured delivery channels.
    """

    delivery_ids = list(
        NotificationDelivery.objects
        .filter(
            notification_id=(
                notification_id
            ),
            status="PENDING",
        )
        .values_list(
            "id",
            flat=True,
        )
    )

    for delivery_id in delivery_ids:
        deliver_notification.delay(
            str(delivery_id)
        )

    return {
        "notification_id": str(
            notification_id
        ),
        "queued": len(
            delivery_ids
        ),
    }


@shared_task
def dispatch_pending_notification_deliveries():
    """
    Recovery task.

    If a worker/server crashes after a delivery row was
    created but before its task was queued, this task can
    rediscover pending deliveries.

    Stage 32C will schedule this periodically with
    Celery Beat.
    """

    delivery_ids = list(
        NotificationDelivery.objects
        .filter(
            status="PENDING",
            channel="EMAIL",
        )
        .values_list(
            "id",
            flat=True,
        )[:500]
    )

    for delivery_id in delivery_ids:
        deliver_notification.delay(
            str(delivery_id)
        )

    return {
        "queued": len(
            delivery_ids
        ),
    }