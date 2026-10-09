from django.contrib import admin

from .models import (
    Payment,
    PaymentAttempt,
    PaymentWebhookEvent,
    Refund,
)

admin.site.register(Payment)
admin.site.register(PaymentAttempt)
admin.site.register(Refund)
admin.site.register(PaymentWebhookEvent)