from django.core.exceptions import ValidationError as DjangoValidationError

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
    parsers,
    permissions,
    response,
    status,
    viewsets,
)
from rest_framework.exceptions import (
    APIException,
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
    OfferingMediaReorderSerializer,
    OfferingMediaUploadSerializer,
    SellerInventorySerializer,
    SellerOfferingMediaSerializer,
    SellerOfferingSerializer,
    SellerPortalOrderSerializer,
    SellerStoreSerializer,
    SellerVendorSerializer,
    StoreImageUploadSerializer,
    VendorDailyMetricSerializer,
)
from apps.inventory.models import (
    InventoryLevel,
    StockMovement,
)
from apps.inventory.services.inventory_service import (
    adjust_stock,
)
from apps.offerings.models import (
    Offering,
    OfferingMedia,
)
from apps.offerings.storage import OfferingStorageUnavailable
from apps.offerings.services.media_service import (
    create_offering_media,
    delete_offering_media,
    reorder_offering_media,
    set_primary_offering_media,
)
from apps.orders.models import (
    SellerOrder,
)
from apps.stores.models import (
    Store,
)
from apps.stores.services.media_service import (
    delete_store_image,
    replace_store_image,
)
from apps.vendors.models import (
    Vendor,
    VendorMembership,
)


CATALOG_MANAGEMENT_ROLES = (
    VendorMembership.Role.OWNER,
    VendorMembership.Role.ADMIN,
    VendorMembership.Role.MANAGER,
    VendorMembership.Role.CATALOG_MANAGER,
)


def require_catalog_permission(
    *,
    user,
    vendor_id,
):
    """
    Require an active vendor membership with permission
    to manage catalog/store media.
    """

    if not user_has_vendor_role(
        user=user,
        vendor_id=vendor_id,
        roles=CATALOG_MANAGEMENT_ROLES,
    ):
        raise PermissionDenied(
            (
                "You cannot manage catalog "
                "media for this vendor."
            )
        )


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

    def _require_media_permission(
        self,
        *,
        store,
    ):
        require_catalog_permission(
            user=self.request.user,
            vendor_id=store.vendor_id,
        )

    @decorators.action(
        detail=True,
        methods=[
            "post",
            "delete",
        ],
        url_path="logo",
        parser_classes=[
            parsers.MultiPartParser,
            parsers.FormParser,
        ],
    )
    def logo(
        self,
        request,
        pk=None,
    ):
        store = self.get_object()

        self._require_media_permission(
            store=store
        )

        if request.method == "DELETE":
            store = delete_store_image(
                store=store,
                field_name="logo",
            )

            return response.Response(
                SellerStoreSerializer(
                    store,
                    context={
                        "request": request,
                    },
                ).data
            )

        serializer = (
            StoreImageUploadSerializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        try:
            store = replace_store_image(
                store=store,
                field_name="logo",
                file=(
                    serializer
                    .validated_data[
                        "file"
                    ]
                ),
            )
        except DjangoValidationError as exc:
            raise ValidationError({"file": exc.messages}) from exc

        return response.Response(
            SellerStoreSerializer(
                store,
                context={
                    "request": request,
                },
            ).data
        )

    @decorators.action(
        detail=True,
        methods=[
            "post",
            "delete",
        ],
        url_path="banner",
        parser_classes=[
            parsers.MultiPartParser,
            parsers.FormParser,
        ],
    )
    def banner(
        self,
        request,
        pk=None,
    ):
        store = self.get_object()

        self._require_media_permission(
            store=store
        )

        if request.method == "DELETE":
            store = delete_store_image(
                store=store,
                field_name="banner",
            )

            return response.Response(
                SellerStoreSerializer(
                    store,
                    context={
                        "request": request,
                    },
                ).data
            )

        serializer = (
            StoreImageUploadSerializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        try:
            store = replace_store_image(
                store=store,
                field_name="banner",
                file=(
                    serializer
                    .validated_data[
                        "file"
                    ]
                ),
            )
        except DjangoValidationError as exc:
            raise ValidationError({"file": exc.messages}) from exc

        return response.Response(
            SellerStoreSerializer(
                store,
                context={
                    "request": request,
                },
            ).data
        )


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
            .prefetch_related(
                "media"
            )
            .order_by(
                "-created_at"
            )
        )

    def _require_media_permission(
        self,
        *,
        offering,
    ):
        require_catalog_permission(
            user=self.request.user,
            vendor_id=(
                offering
                .store
                .vendor_id
            ),
        )

    @decorators.action(
        detail=True,
        methods=[
            "get",
            "post",
        ],
        url_path="media",
        parser_classes=[
            parsers.MultiPartParser,
            parsers.FormParser,
        ],
    )
    def media(
        self,
        request,
        pk=None,
    ):
        offering = self.get_object()

        if request.method == "GET":
            media_items = (
                offering.media
                .all()
                .order_by(
                    "sort_order",
                    "created_at",
                )
            )

            return response.Response(
                SellerOfferingMediaSerializer(
                    media_items,
                    many=True,
                    context={
                        "request": request,
                    },
                ).data
            )

        self._require_media_permission(
            offering=offering
        )

        serializer = (
            OfferingMediaUploadSerializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        data = serializer.validated_data

        try:
            media = create_offering_media(
                offering=offering,
                file=data["file"],
                media_type=(
                    data["media_type"]
                ),
                alt_text=data.get(
                    "alt_text",
                    "",
                ),
                sort_order=data.get(
                    "sort_order",
                    0,
                ),
                is_primary=data.get(
                    "is_primary",
                    False,
                ),
            )

        except DjangoValidationError as exc:
            raise ValidationError({"file": exc.messages}) from exc
        except OfferingStorageUnavailable as exc:
            error = APIException("Media storage is temporarily unavailable. Please try again.")
            error.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            raise error from exc
        except ValueError as exc:
            raise ValidationError(
                {
                    "file": str(exc),
                }
            ) from exc

        return response.Response(
            SellerOfferingMediaSerializer(
                media,
                context={
                    "request": request,
                },
            ).data,
            status=(
                status.HTTP_201_CREATED
            ),
        )

    @extend_schema(
        parameters=[OpenApiParameter("media_id", OpenApiTypes.UUID, OpenApiParameter.PATH)],
    )
    @decorators.action(
        detail=True,
        methods=[
            "delete",
        ],
        url_path=(
            r"media/"
            r"(?P<media_id>[^/.]+)"
        ),
    )
    def delete_media(
        self,
        request,
        pk=None,
        media_id=None,
    ):
        offering = self.get_object()

        self._require_media_permission(
            offering=offering
        )

        media = get_object_or_404(
            OfferingMedia,
            pk=media_id,
            offering=offering,
        )

        delete_offering_media(
            media=media
        )

        return response.Response(
            status=(
                status
                .HTTP_204_NO_CONTENT
            )
        )

    @extend_schema(
        parameters=[OpenApiParameter("media_id", OpenApiTypes.UUID, OpenApiParameter.PATH)],
    )
    @decorators.action(
        detail=True,
        methods=[
            "post",
        ],
        url_path=(
            r"media/"
            r"(?P<media_id>[^/.]+)/"
            r"primary"
        ),
    )
    def primary_media(
        self,
        request,
        pk=None,
        media_id=None,
    ):
        offering = self.get_object()

        self._require_media_permission(
            offering=offering
        )

        media = get_object_or_404(
            OfferingMedia,
            pk=media_id,
            offering=offering,
        )

        media = (
            set_primary_offering_media(
                media=media
            )
        )

        return response.Response(
            SellerOfferingMediaSerializer(
                media,
                context={
                    "request": request,
                },
            ).data
        )

    @decorators.action(
        detail=True,
        methods=[
            "patch",
        ],
        url_path="media-order",
    )
    def reorder_media(
        self,
        request,
        pk=None,
    ):
        offering = self.get_object()

        self._require_media_permission(
            offering=offering
        )

        serializer = (
            OfferingMediaReorderSerializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        try:
            media_items = (
                reorder_offering_media(
                    offering=offering,
                    items=(
                        serializer
                        .validated_data[
                            "items"
                        ]
                    ),
                )
            )

        except ValueError as exc:
            raise ValidationError(
                {
                    "items": str(exc),
                }
            ) from exc

        return response.Response(
            SellerOfferingMediaSerializer(
                media_items,
                many=True,
                context={
                    "request": request,
                },
            ).data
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
        methods=[
            "post",
        ],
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
    queryset = (
        SellerOrder.objects.none()
    )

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
    queryset = VendorDailyMetric.objects.none()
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
        methods=[
            "get",
        ],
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
            queryset = (
                queryset.filter(
                    date__gte=start_date
                )
            )

        if end_date:
            queryset = (
                queryset.filter(
                    date__lte=end_date
                )
            )

        return response.Response(
            VendorDailyMetricSerializer(
                queryset[:365],
                many=True,
            ).data
        )