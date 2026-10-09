from django.contrib import admin

from .models import (
    Coupon,
    Promotion,
    PromotionRedemption,
)

admin.site.register(Promotion)
admin.site.register(Coupon)
admin.site.register(PromotionRedemption)