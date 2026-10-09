from django.contrib import admin

from .models import (
    CartShippingSelection,
    Shipment,
    ShipmentItem,
    ShippingMethod,
    TrackingEvent,
)

admin.site.register(ShippingMethod)
admin.site.register(CartShippingSelection)
admin.site.register(Shipment)
admin.site.register(ShipmentItem)
admin.site.register(TrackingEvent)