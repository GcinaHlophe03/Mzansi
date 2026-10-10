from django.contrib import admin

from .models import (
    OfferingAlert,
    SavedOffering,
    SavedStore,
)

admin.site.register(SavedOffering)
admin.site.register(SavedStore)
admin.site.register(OfferingAlert)