from django.db.models import Exists, OuterRef, Q
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view

from rest_framework import (
    filters,
    permissions,
    viewsets,
)

from apps.analytics.models import AnalyticsEvent
from apps.analytics.services.analytics_service import record_directory_event
from rest_framework.response import Response

from apps.offerings.models import Offering
from apps.stores.api.serializers import (
    PublicStoreSerializer,
)
from apps.stores.models import Store
from apps.vendors.models import Vendor


def public_stores():
    verified = Q(vendor__status=Vendor.Status.ACTIVE, vendor__verification_status=Vendor.VerificationStatus.VERIFIED)
    directory_approved = Q(
        directory_review_state=Store.DirectoryReviewState.APPROVED,
        vendor__status__in=[Vendor.Status.DRAFT, Vendor.Status.ACTIVE],
    ) & ~Q(vendor__verification_status=Vendor.VerificationStatus.REJECTED)
    return Store.objects.filter(verified | directory_approved, status=Store.Status.ACTIVE).exclude(
        directory_review_state__in=[Store.DirectoryReviewState.REJECTED, Store.DirectoryReviewState.CHANGES],
    ).select_related("vendor", "category__parent").order_by("name", "pk")


@extend_schema_view(list=extend_schema(parameters=[OpenApiParameter(name, str) for name in ("category", "province", "city")]))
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

    def retrieve(self, request, *args, **kwargs):
        store = self.get_object()
        record_directory_event(event_type=AnalyticsEvent.EventType.STORE_VIEW, store=store)
        return Response(self.get_serializer(store).data)

    def get_queryset(self):
        stores = public_stores()
        if self.action != "list":
            return stores
        for field in ("province", "city"):
            location = self.request.query_params.get(field, "").strip()
            if location:
                stores = stores.filter(**{f"{field}__iexact": location})
        category = self.request.query_params.get("category")
        if not category:
            return stores
        matching_offerings = Offering.objects.filter(
            store_id=OuterRef("pk"), status="ACTIVE", category__is_active=True,
        ).filter(Q(category__slug=category) | Q(category__parent__slug=category))
        return stores.filter(
            Q(category__slug=category, category__is_active=True)
            | Q(category__parent__slug=category, category__is_active=True)
            | (Q(category__isnull=True) & Exists(matching_offerings))
        )
