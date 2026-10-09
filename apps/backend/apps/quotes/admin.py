from django.contrib import admin

from .models import (
    Quote,
    QuoteLineItem,
    QuoteRequest,
    QuoteRequestAttachment,
)

admin.site.register(QuoteRequest)
admin.site.register(QuoteRequestAttachment)
admin.site.register(Quote)
admin.site.register(QuoteLineItem)