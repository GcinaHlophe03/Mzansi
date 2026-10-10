from django.utils import timezone

from rest_framework import (
    decorators,
    permissions,
    response,
    viewsets,
)

from apps.notifications.api.serializers import (
    NotificationSerializer,
)
from apps.notifications.models import (
    Notification,
)
from apps.notifications.services.notification_service import (
    mark_notification_read,
)


class NotificationViewSet(
    viewsets.ReadOnlyModelViewSet
):
    # Used by schema generation to determine
    # the model and UUID primary key.
    queryset = (
        Notification.objects.none()
    )

    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        NotificationSerializer
    )

    def get_queryset(
        self,
    ):
        return (
            Notification.objects
            .filter(
                user=self.request.user
            )
            .order_by(
                "-created_at"
            )
        )

    @decorators.action(
        detail=True,
        methods=["post"],
        url_path="read",
    )
    def read(
        self,
        request,
        pk=None,
    ):
        notification = (
            self.get_object()
        )

        mark_notification_read(
            notification
        )

        return response.Response(
            {
                "read": True,
            }
        )

    @decorators.action(
        detail=False,
        methods=["post"],
        url_path="read-all",
    )
    def read_all(
        self,
        request,
    ):
        count = (
            self.get_queryset()
            .filter(
                read_at__isnull=True
            )
            .update(
                read_at=timezone.now()
            )
        )

        return response.Response(
            {
                "updated": count,
            }
        )