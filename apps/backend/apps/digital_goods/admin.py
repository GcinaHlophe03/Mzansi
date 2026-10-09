from django.contrib import admin

from .models import (
    DigitalAsset,
    DigitalDownloadEvent,
    DigitalEntitlement,
    DigitalLicense,
    DigitalProduct,
)

admin.site.register(DigitalProduct)
admin.site.register(DigitalAsset)
admin.site.register(DigitalEntitlement)
admin.site.register(DigitalLicense)
admin.site.register(DigitalDownloadEvent)