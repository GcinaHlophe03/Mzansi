import logging

from django.conf import settings
from django.contrib import admin, messages

from .models import Notification, NotificationDelivery, NotificationPreference
from .gmail import GmailDeliveryError
from .tasks import deliver_notification

logger = logging.getLogger(__name__)


@admin.register(NotificationDelivery)
class NotificationDeliveryAdmin(admin.ModelAdmin):
    list_display = ("id", "subject", "recipient", "channel", "status")
    list_filter = ("channel", "status")
    list_select_related = ("notification__user",)
    search_fields = ("=id", "=notification__id", "notification__title", "notification__user__email")
    actions = ("retry_email",)

    @admin.display(description="Subject", ordering="notification__title")
    def subject(self, delivery):
        return delivery.notification.title

    @admin.display(description="Recipient", ordering="notification__user__email")
    def recipient(self, delivery):
        return delivery.notification.user.email

    @admin.action(description="Retry selected pending or failed emails", permissions=["change"])
    def retry_email(self, request, queryset):
        retryable = queryset.filter(channel=NotificationDelivery.Channel.EMAIL, status__in=["PENDING", "FAILED"])
        submitted = failed = 0
        details = set()
        for delivery_id in retryable.values_list("id", flat=True).iterator():
            try:
                result = deliver_notification.delay(str(delivery_id))
                if settings.CELERY_TASK_ALWAYS_EAGER and result.failed():
                    failed += 1
                    error = result.result
                    if isinstance(error, GmailDeliveryError):
                        details.add(str(error))
                    else:
                        details.add(f"Email backend: {settings.EMAIL_BACKEND}. Error type: {type(error).__name__}.")
                    logger.warning("Notification delivery %s failed (%s)", delivery_id, type(error).__name__)
                else:
                    submitted += 1
            except GmailDeliveryError as error:
                details.add(str(error))
                logger.warning("Gmail notification delivery %s failed: %s", delivery_id, error)
                failed += 1
            except Exception as error:
                details.add(f"Retry failed before completion ({type(error).__name__}). Email backend: {settings.EMAIL_BACKEND}.")
                logger.warning("Could not retry notification delivery %s (%s)", delivery_id, type(error).__name__)
                failed += 1
        if submitted:
            self.message_user(request, f"Submitted {submitted} email retries. Check the delivery status for the result.")
        if failed:
            detail = " ".join(sorted(details))
            self.message_user(request, f"{failed} email retries failed. {detail}", level=messages.ERROR)
        if not submitted and not failed:
            self.message_user(request, "Select a pending or failed Email delivery.", level=messages.WARNING)


admin.site.register(Notification)
admin.site.register(NotificationPreference)
