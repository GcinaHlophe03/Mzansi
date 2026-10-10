from django.contrib import admin

from .models import (
    Notification,
    NotificationDelivery,
    NotificationPreference,
)

admin.site.register(Notification)
admin.site.register(NotificationPreference)
admin.site.register(NotificationDelivery)