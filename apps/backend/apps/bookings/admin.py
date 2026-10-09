from django.contrib import admin

from .models import (
    AvailabilityException,
    AvailabilityRule,
    BookableResource,
    BookableService,
    BookableServiceResource,
    Booking,
    BookingHold,
)

admin.site.register(BookableService)
admin.site.register(BookableResource)
admin.site.register(BookableServiceResource)
admin.site.register(AvailabilityRule)
admin.site.register(AvailabilityException)
admin.site.register(BookingHold)
admin.site.register(Booking)