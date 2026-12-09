from rest_framework import (
    filters,
    permissions,
    viewsets,
)

from apps.stores.api.serializers import (
    PublicStoreSerializer,
)
from apps.stores.models import Store


def public_stores():
    return Store.objects.filter(
        status=Store.Status.ACTIVE,
        vendor__status="ACTIVE",
        vendor__verification_status="VERIFIED",
    ).select_related("vendor").order_by("name", "pk")


class PublicStoreViewSet(
    viewsets.ReadOnlyModelViewSet
):
    permission_classes = [
        permissions.AllowAny,
    ]

    serializer_class = (
        PublicStoreSerializer
    )

    lookup_field = "slug"

    filter_backends = [filters.SearchFilter]
    search_fields = ["name", "short_description", "description", "vendor__trading_name"]

    def get_queryset(self):
        return public_stores()
