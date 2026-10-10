from django.shortcuts import (
    get_object_or_404,
)

from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiTypes,
    extend_schema,
)

from rest_framework import (
    decorators,
    permissions,
    response,
    viewsets,
)
from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from apps.analytics.models import (
    VendorDailyMetric,
)
from apps.api.permissions import (
    INVENTORY_MANAGEMENT_ROLES,
    accessible_vendor_ids,
    user_has_vendor_role,
)
from apps.api.v1.seller.serializers import (
    InventoryAdjustmentSerializer,
    SellerInventorySerializer,
    SellerOfferingSerializer,
    SellerPortalOrderSerializer,
    SellerStoreSerializer,
    SellerVendorSerializer,
    VendorDailyMetricSerializer,
)
from apps.inventory.models import (
    InventoryLevel,
    StockMovement,
)
from apps.inventory.services.inventory_service import (
    adjust_stock,
)
from apps.offerings.models import Offering
from apps.orders.models import SellerOrder
from apps.stores.models import Store
from apps.vendors.models import Vendor


class SellerVendorViewSet(
    viewsets.ReadOnlyModelViewSet
):
    queryset = Vendor.objects.none()

    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        SellerVendorSerializer
    )

    def get_queryset(
        self,
    ):
        return (
            Vendor.objects
            .filter(
                id__in=(
                    accessible_vendor_ids(
                        self.request.user
                    )
                )
            )
            .distinct()
        )


class SellerStoreViewSet(
    viewsets.ReadOnlyModelViewSet
):
    queryset = Store.objects.none()

    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        SellerStoreSerializer
    )

    def get_queryset(
        self,
    ):
        queryset = (
            Store.objects
            .filter(
                vendor_id__in=(
                    accessible_vendor_ids(
                        self.request.user
                    )
                )
            )
            .select_related(
                "vendor"
            )
        )

        vendor_id = (
            self.request
            .query_params
            .get("vendor")
        )

        if vendor_id:
            queryset = (
                queryset.filter(
                    vendor_id=vendor_id
                )
            )

        return queryset


class SellerOfferingViewSet(
    viewsets.ReadOnlyModelViewSet
):
    queryset = Offering.objects.none()

    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        SellerOfferingSerializer
    )

    filterset_fields = [
        "store",
        "status",
        "offering_type",
        "category",
    ]

    def get_queryset(
        self,
    ):
        return (
            Offering.objects
            .filter(
                store__vendor_id__in=(
                    accessible_vendor_ids(
                        self.request.user
                    )
                )
            )
            .select_related(
                "store",
                "store__vendor",
                "category",
            )
            .order_by(
                "-created_at"
            )
        )


class SellerInventoryViewSet(
    viewsets.ReadOnlyModelViewSet
):
    queryset = (
        InventoryLevel.objects.none()
    )

    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        SellerInventorySerializer
    )

    def get_queryset(
        self,
    ):
        queryset = (
            InventoryLevel.objects
            .filter(
                location__vendor_id__in=(
                    accessible_vendor_ids(
                        self.request.user
                    )
                )
            )
            .select_related(
                "variant",
                (
                    "variant__product__"
                    "offering"
                ),
                "location",
            )
        )

        vendor_id = (
            self.request
            .query_params
            .get("vendor")
        )

        if vendor_id:
            queryset = (
                queryset.filter(
                    location__vendor_id=(
                        vendor_id
                    )
                )
            )

        return queryset

    @decorators.action(
        detail=True,
        methods=["post"],
        url_path="adjust",
    )
    def adjust(
        self,
        request,
        pk=None,
    ):
        level = self.get_object()

        vendor_id = (
            level.location.vendor_id
        )

        if not user_has_vendor_role(
            user=request.user,
            vendor_id=vendor_id,
            roles=(
                INVENTORY_MANAGEMENT_ROLES
            ),
        ):
            raise PermissionDenied(
                (
                    "You cannot manage "
                    "inventory for this vendor."
                )
            )

        serializer = (
            InventoryAdjustmentSerializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        data = serializer.validated_data

        try:
            updated = adjust_stock(
                inventory_level=level,
                quantity_delta=(
                    data[
                        "quantity_delta"
                    ]
                ),
                movement_type=(
                    StockMovement
                    .MovementType
                    .CORRECTION
                ),
                actor=request.user,
                note=data.get(
                    "note",
                    "",
                ),
            )

        except ValueError as exc:
            raise ValidationError(
                {
                    "quantity_delta": (
                        str(exc)
                    )
                }
            ) from exc

        return response.Response(
            SellerInventorySerializer(
                updated,
                context={
                    "request": request,
                },
            ).data
        )


class SellerOrderViewSet(
    viewsets.ReadOnlyModelViewSet
):
    queryset = SellerOrder.objects.none()

    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        SellerPortalOrderSerializer
    )

    filterset_fields = [
        "vendor",
        "store",
        "status",
    ]

    def get_queryset(
        self,
    ):
        return (
            SellerOrder.objects
            .filter(
                vendor_id__in=(
                    accessible_vendor_ids(
                        self.request.user
                    )
                )
            )
            .select_related(
                "order",
                "vendor",
                "store",
            )
            .prefetch_related(
                "items"
            )
            .order_by(
                "-created_at"
            )
        )


class SellerAnalyticsViewSet(
    viewsets.GenericViewSet
):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        VendorDailyMetricSerializer
    )

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="vendor_id",
                type=OpenApiTypes.UUID,
                location=(
                    OpenApiParameter.PATH
                ),
                required=True,
            ),
            OpenApiParameter(
                name="start_date",
                type=OpenApiTypes.DATE,
                location=(
                    OpenApiParameter.QUERY
                ),
                required=False,
            ),
            OpenApiParameter(
                name="end_date",
                type=OpenApiTypes.DATE,
                location=(
                    OpenApiParameter.QUERY
                ),
                required=False,
            ),
        ],
        responses={
            200: (
                VendorDailyMetricSerializer(
                    many=True
                )
            ),
        },
    )
    @decorators.action(
        detail=False,
        methods=["get"],
        url_path=(
            r"vendor/"
            r"(?P<vendor_id>[^/.]+)"
        ),
    )
    def vendor_metrics(
        self,
        request,
        vendor_id=None,
    ):
        vendor = get_object_or_404(
            Vendor,
            pk=vendor_id,
        )

        if not user_has_vendor_role(
            user=request.user,
            vendor_id=vendor.id,
        ):
            raise PermissionDenied(
                (
                    "You cannot access "
                    "analytics for this vendor."
                )
            )

        queryset = (
            VendorDailyMetric.objects
            .filter(
                vendor=vendor
            )
            .order_by(
                "-date"
            )
        )

        start_date = (
            request.query_params.get(
                "start_date"
            )
        )

        end_date = (
            request.query_params.get(
                "end_date"
            )
        )

        if start_date:
            queryset = queryset.filter(
                date__gte=start_date
            )

        if end_date:
            queryset = queryset.filter(
                date__lte=end_date
            )

        return response.Response(
            VendorDailyMetricSerializer(
                queryset[:365],
                many=True,
            ).data
        )