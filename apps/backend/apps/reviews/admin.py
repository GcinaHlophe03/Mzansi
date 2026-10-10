from django.contrib import admin

from .models import (
    OfferingRatingSummary,
    Review,
    ReviewReply,
)

admin.site.register(Review)
admin.site.register(ReviewReply)
admin.site.register(OfferingRatingSummary)