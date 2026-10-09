from django.contrib import admin

from .models import (
    Service,
    ServiceArea,
    ServicePackage,
)

admin.site.register(Service)
admin.site.register(ServiceArea)
admin.site.register(ServicePackage)