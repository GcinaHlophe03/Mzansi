from django.contrib import admin

from .models import (
    AnalyticsEvent,
    PlatformDailyMetric,
    VendorDailyMetric,
)

admin.site.register(AnalyticsEvent)
admin.site.register(VendorDailyMetric)
admin.site.register(PlatformDailyMetric)