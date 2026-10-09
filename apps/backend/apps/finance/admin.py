from django.contrib import admin

from .models import (
    Payout,
    VendorBalance,
    VendorLedgerEntry,
)

admin.site.register(VendorBalance)
admin.site.register(VendorLedgerEntry)
admin.site.register(Payout)