from django.db.models import Exists, OuterRef, Q
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view

from rest_framework import (
    filters,
    permissions,
    viewsets,
)

from apps.offerings.models import Offering
from apps.stores.api.serializers import (
    PublicStoreSerializer,
)
from apps.stores.models import Store


def public_stores():
    return Store.objects.filter(
        status=Store.Status.ACTIVE,
        vendor__status="ACTIVE",
        vendor__verification_status="VERIFIED",
    ).select_related("vendor", "category").order_by("name", "pk")


@extend_schema_view(list=extend_schema(parameters=[OpenApiParameter("category", str)]))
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
    search_fields = ["name", "short_description", "description", "vendor__trading_name", "city", "province"]

    def get_queryset(self):
        stores = public_stores()
        category = self.request.query_params.get("category")
        if self.action != "list" or not category:
            return stores
        matching_offerings = Offering.objects.filter(
            store_id=OuterRef("pk"), status="ACTIVE", category__is_active=True,
        ).filter(Q(category__slug=category) | Q(category__parent__slug=category))
        return stores.filter(
            Q(category__slug=category, category__is_active=True)
            | Q(category__parent__slug=category, category__is_active=True)
            | (Q(category__isnull=True) & Exists(matching_offerings))
        )
