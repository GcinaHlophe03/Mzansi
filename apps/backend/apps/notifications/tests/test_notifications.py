from django.test import TestCase

from apps.accounts.models import User
from apps.notifications.models import (
    NotificationDelivery,
)
from apps.notifications.services.notification_service import (
    create_notification,
)


class NotificationTests(TestCase):

    def test_default_notification_creates_delivery_jobs(
        self,
    ):
        user = User.objects.create_user(
            email="notify@mzansi.co.za",
            password="Password123!",
        )

        notification = create_notification(
            user=user,
            event_key="order_paid",
            title="Order paid",
        )

        self.assertTrue(
            notification.deliveries.filter(
                channel=(
                    NotificationDelivery
                    .Channel
                    .EMAIL
                )
            ).exists()
        )

        self.assertTrue(
            notification.deliveries.filter(
                channel=(
                    NotificationDelivery
                    .Channel
                    .PUSH
                )
            ).exists()
        )