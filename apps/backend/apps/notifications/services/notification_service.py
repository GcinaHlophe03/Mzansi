from django.db import transaction
from django.utils import timezone


from apps.notifications.models import (
    Notification,
    NotificationDelivery,
    NotificationPreference,
)

from apps.notifications.tasks import (
    queue_notification_deliveries,
)


@transaction.atomic
def create_notification(
    *,
    user,
    event_key,
    title,
    body="",
    data=None,
):
    preference = (
        NotificationPreference.objects
        .filter(
            user=user,
            event_key=event_key,
        )
        .first()
    )

    notification = (
        Notification.objects.create(
            user=user,
            event_key=event_key,
            title=title,
            body=body,
            data=data or {},
        )
    )

    settings = {
        "email": (
            preference.email_enabled
            if preference
            else True
        ),
        "sms": (
            preference.sms_enabled
            if preference
            else False
        ),
        "push": (
            preference.push_enabled
            if preference
            else True
        ),
    }

    if settings["email"]:
        NotificationDelivery.objects.create(
            notification=notification,
            channel=(
                NotificationDelivery
                .Channel
                .EMAIL
            ),
        )

    if settings["sms"]:
        NotificationDelivery.objects.create(
            notification=notification,
            channel=(
                NotificationDelivery
                .Channel
                .SMS
            ),
        )

    if settings["push"]:
        NotificationDelivery.objects.create(
            notification=notification,
            channel=(
                NotificationDelivery
                .Channel
                .PUSH
            ),
        )
        notification_id = str(
            notification.id
        )

        transaction.on_commit(
            lambda: (
                queue_notification_deliveries
                .delay(notification_id)
            )
        )

    return notification


def mark_notification_read(
    notification,
):
    if not notification.read_at:
        notification.read_at = (
            timezone.now()
        )

        notification.save(
            update_fields=["read_at"]
        )

    return notification