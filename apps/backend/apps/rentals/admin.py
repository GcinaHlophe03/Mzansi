from django.contrib import admin

from .models import (
    RentalHold,
    RentalOffering,
    RentalReservation,
    RentalUnit,
    RentalUnitBlock,
)

admin.site.register(RentalOffering)
admin.site.register(RentalUnit)
admin.site.register(RentalUnitBlock)
admin.site.register(RentalHold)
admin.site.register(RentalReservation)