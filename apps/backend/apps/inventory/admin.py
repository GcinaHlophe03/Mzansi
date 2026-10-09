from django.contrib import admin

from .models import (
    InventoryLevel,
    InventoryLocation,
    StockMovement,
    StockReservation,
)

admin.site.register(InventoryLocation)
admin.site.register(InventoryLevel)
admin.site.register(StockMovement)
admin.site.register(StockReservation)