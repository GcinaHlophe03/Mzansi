from rest_framework import serializers

from apps.notifications.models import (
    Notification,
)


class NotificationSerializer(
    serializers.ModelSerializer
):
    class Meta:
        model = Notification

        fields = [
            "id",
            "event_key",
            "title",
            "body",
            "data",
            "read_at",
            "created_at",
        ]