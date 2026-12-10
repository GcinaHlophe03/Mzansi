from django.contrib.postgres.search import SearchQuery, SearchRank
from django.db import connection
from django.db.models.functions import Lower
from django.utils import timezone
from django.db.models import Avg, Case, Exists, F, IntegerField, OuterRef, Q, Subquery, When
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
from apps.reviews.models import Review
from apps.stores.api.serializers import (
    PublicStoreSerializer,
)
from apps.stores.models import DirectoryPromotion, Store, directory_search_vector
from apps.subscriptions.constants import FeatureKeys
from apps.subscriptions.selectors.subscription_selectors import current_feature_assignments
from apps.vendors.models import Vendor


def public_stores():
    verified = Q(vendor__status=Vendor.Status.ACTIVE, vendor__verification_status=Vendor.VerificationStatus.VERIFIED)
    directory_approved = Q(
        directory_review_state=Store.DirectoryReviewState.APPROVED,
        vendor__status__in=[Vendor.Status.DRAFT, Vendor.Status.ACTIVE],
    ) & ~Q(vendor__verification_status=Vendor.VerificationStatus.REJECTED)
    return Store.objects.filter(verified | directory_approved, status=Store.Status.ACTIVE).exclude(
        directory_review_state__in=[
            Store.DirectoryReviewState.SUBMITTED, Store.DirectoryReviewState.REJECTED,
            Store.DirectoryReviewState.CHANGES,
        ],
    ).select_related("vendor", "category__parent").order_by("name", "pk")


def active_directory_promotions():
    now = timezone.now()
    eligible = current_feature_assignments(FeatureKeys.CUSTOM_PROMOTIONS, "store__vendor_id")
    return DirectoryPromotion.objects.filter(
        Q(managed_by_staff=True) | Exists(eligible),
        Q(starts_at__isnull=True) | Q(starts_at__lte=now),
        Q(ends_at__isnull=True) | Q(ends_at__gt=now),
        is_visible=True,
    )


def premium_stores(stores=None):
    if stores is None:
        stores = public_stores()
    return stores.annotate(premium=Exists(current_feature_assignments(FeatureKeys.FEATURED_LISTINGS, "vendor_id")))


def ranked_stores(stores, featured):
    if featured:
        rating = Review.objects.filter(
            offering__store_id=OuterRef("pk"), status=Review.Status.PUBLISHED, is_verified_transaction=True,
        ).order_by().values("offering__store_id").annotate(average=Avg("rating")).values("average")
        return premium_stores(stores).filter(premium=True).annotate(
            average_rating=Subquery(rating),
        ).filter(average_rating__isnull=False).order_by(
            "-average_rating", F("feature_priority").asc(nulls_last=True), "name", "pk",
        )
    return premium_stores(stores).order_by(
        "-premium", Case(When(premium=True, then=F("feature_priority")), output_field=IntegerField()).asc(nulls_last=True), "name", "pk",
    )


class DirectorySearchFilter(filters.SearchFilter):
    def filter_queryset(self, request, queryset, view):
        term = request.query_params.get(self.search_param, "").strip()[:160]
        if view.action == "list" and request.query_params.get("ordering") == "name":
            return queryset.filter(name__icontains=term) if term else queryset
        if not term or view.action != "list" or connection.vendor != "postgresql":
            return super().filter_queryset(request, queryset, view)
        vector = directory_search_vector()
        query = SearchQuery(term, search_type="websearch", config="english")
        indexed = queryset.alias(search_vector=vector).filter(search_vector=query)
        if not indexed.exists():
            return super().filter_queryset(request, queryset, view)
        return indexed.alias(relevance=SearchRank(vector, query)).order_by(
            *queryset.query.order_by[:1], "-relevance", *queryset.query.order_by[1:],
        )


@extend_schema_view(list=extend_schema(parameters=[OpenApiParameter(name, str) for name in ("category", "province", "city", "featured", "premium", "ordering", "letter")]))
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

    filter_backends = [DirectorySearchFilter]
    search_fields = ["name", "short_description", "description", "vendor__trading_name", "city", "province", "category__name"]

    def retrieve(self, request, *args, **kwargs):
        store = self.get_object()
        record_directory_event(event_type=AnalyticsEvent.EventType.STORE_VIEW, store=store)
        return Response(self.get_serializer(store).data)

    def get_queryset(self):
        stores = public_stores().annotate(has_promotions=Exists(
            active_directory_promotions().filter(store_id=OuterRef("pk")),
        ))
        if self.action != "list":
            return stores
        for field in ("province", "city"):
            location = self.request.query_params.get(field, "").strip()
            if location:
                stores = stores.filter(**{f"{field}__iexact": location})
        if self.request.query_params.get("premium") == "1":
            stores = premium_stores(stores).filter(premium=True)
        if self.request.query_params.get("ordering") == "name":
            stores = stores.order_by(Lower("name"), "pk")
            letter = self.request.query_params.get("letter", "")
            if len(letter) == 1 and letter.isascii() and letter.isalpha():
                stores = stores.filter(name__istartswith=letter)
        else:
            stores = ranked_stores(stores, self.request.query_params.get("featured") == "1")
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
