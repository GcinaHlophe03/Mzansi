from django.contrib.postgres.search import (
    SearchQuery,
    SearchRank,
    SearchVector,
)
from django.db.models import Q

from apps.offerings.models import Offering
from apps.search.models import SearchQueryLog


def search_offerings(
    *,
    query="",
    category=None,
    offering_type=None,
    store=None,
    vendor=None,
    min_price=None,
    max_price=None,
    ordering="relevance",
    user=None,
    log_query=True,
):
    queryset = (
        Offering.objects
        .filter(
            status=Offering.Status.ACTIVE,
            store__status="ACTIVE",
            store__vendor__status="ACTIVE",
            store__vendor__verification_status=(
                "VERIFIED"
            ),
            category__is_active=True,
        )
        .select_related(
            "store",
            "store__vendor",
            "category",
            "rating_summary",
        )
        .prefetch_related("media")
    )

    if category:
        queryset = queryset.filter(
            category=category
        )

    if offering_type:
        queryset = queryset.filter(
            offering_type=offering_type
        )

    if store:
        queryset = queryset.filter(
            store=store
        )

    if vendor:
        queryset = queryset.filter(
            store__vendor=vendor
        )

    if min_price is not None:
        queryset = queryset.filter(
            base_price__gte=min_price
        )

    if max_price is not None:
        queryset = queryset.filter(
            base_price__lte=max_price
        )

    if query:
        vector = (
            SearchVector(
                "title",
                weight="A",
            )
            + SearchVector(
                "short_description",
                weight="B",
            )
            + SearchVector(
                "description",
                weight="C",
            )
            + SearchVector(
                "category__name",
                weight="B",
            )
            + SearchVector(
                "store__name",
                weight="B",
            )
            + SearchVector(
                "store__vendor__trading_name",
                weight="C",
            )
        )

        search_query = SearchQuery(
            query,
            search_type="websearch",
        )

        queryset = (
            queryset
            .annotate(
                search_rank=SearchRank(
                    vector,
                    search_query,
                )
            )
            .filter(
                Q(search_rank__gte=0.05)
                | Q(
                    title__icontains=query
                )
            )
        )

    if ordering == "price_low":
        queryset = queryset.order_by(
            "base_price"
        )

    elif ordering == "price_high":
        queryset = queryset.order_by(
            "-base_price"
        )

    elif ordering == "newest":
        queryset = queryset.order_by(
            "-published_at"
        )

    elif query:
        queryset = queryset.order_by(
            "-search_rank",
            "-published_at",
        )

    else:
        queryset = queryset.order_by(
            "-published_at"
        )

    if log_query:
        result_count = queryset.count()

        SearchQueryLog.objects.create(
            user=user,
            query=query,
            filters={
                "offering_type": (
                    offering_type
                ),
                "min_price": (
                    str(min_price)
                    if min_price
                    is not None
                    else None
                ),
                "max_price": (
                    str(max_price)
                    if max_price
                    is not None
                    else None
                ),
            },
            result_count=result_count,
        )

    return queryset