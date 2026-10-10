from django.shortcuts import get_object_or_404

from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiTypes,
    extend_schema,
)

from rest_framework import (
    decorators,
    permissions,
    response,
    status,
    viewsets,
)
from rest_framework.exceptions import (
    ValidationError,
)

from apps.bookings.models import BookingHold
from apps.carts.api.serializers import (
    AddProductSerializer,
    AddServiceSerializer,
    CartSerializer,
    DigitalProductCartSerializer,
    HoldSerializer,
    QuoteCartSerializer,
    ShippingSelectionSerializer,
    UpdateCartItemSerializer,
)
from apps.carts.models import CartItem
from apps.carts.services.cart_service import (
    add_booking_hold,
    add_digital_product,
    add_physical_product,
    add_quote,
    add_rental_hold,
    add_service,
    get_or_create_active_cart,
    remove_cart_item,
    set_cart_item_quantity,
)
from apps.digital_goods.models import (
    DigitalProduct,
)
from apps.inventory.exceptions import (
    InsufficientStock,
)
from apps.products.models import ProductVariant
from apps.quotes.models import Quote
from apps.rentals.models import RentalHold
from apps.service_offerings.models import (
    Service,
    ServicePackage,
)
from apps.shipping.models import (
    CartShippingSelection,
    ShippingMethod,
)


class CartViewSet(
    viewsets.GenericViewSet
):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = CartSerializer

    def _cart(
        self,
    ):
        return get_or_create_active_cart(
            user=self.request.user
        )

    @decorators.action(
        detail=False,
        methods=["get"],
        url_path="current",
    )
    def current(
        self,
        request,
    ):
        cart = self._cart()

        return response.Response(
            CartSerializer(
                cart,
                context={
                    "request": request,
                },
            ).data
        )

    @decorators.action(
        detail=False,
        methods=["post"],
        url_path="add-product",
    )
    def add_product(
        self,
        request,
    ):
        serializer = AddProductSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        variant = get_object_or_404(
            ProductVariant.objects
            .select_related(
                "product__offering__store"
            ),
            pk=serializer.validated_data[
                "variant_id"
            ],
            is_active=True,
            product__offering__status=(
                "ACTIVE"
            ),
            product__offering__store__status=(
                "ACTIVE"
            ),
        )

        cart = self._cart()

        try:
            add_physical_product(
                cart=cart,
                variant=variant,
                quantity=(
                    serializer
                    .validated_data[
                        "quantity"
                    ]
                ),
            )

        except InsufficientStock as exc:
            raise ValidationError(
                {
                    "quantity": str(exc)
                }
            ) from exc

        cart.refresh_from_db()

        return response.Response(
            CartSerializer(
                cart,
                context={
                    "request": request,
                },
            ).data,
            status=status.HTTP_200_OK,
        )

    @decorators.action(
        detail=False,
        methods=["post"],
        url_path="add-service",
    )
    def add_service_item(
        self,
        request,
    ):
        serializer = AddServiceSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        service = get_object_or_404(
            Service.objects.select_related(
                "offering"
            ),
            pk=serializer.validated_data[
                "service_id"
            ],
            offering__status="ACTIVE",
        )

        package = None

        package_id = (
            serializer
            .validated_data
            .get("package_id")
        )

        if package_id:
            package = get_object_or_404(
                ServicePackage,
                pk=package_id,
                service=service,
                is_active=True,
            )

        cart = self._cart()

        add_service(
            cart=cart,
            service=service,
            package=package,
        )

        return response.Response(
            CartSerializer(
                cart,
                context={
                    "request": request,
                },
            ).data
        )

    @decorators.action(
        detail=False,
        methods=["post"],
        url_path="add-booking",
    )
    def add_booking_item(
        self,
        request,
    ):
        serializer = HoldSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        hold = get_object_or_404(
            BookingHold,
            pk=serializer.validated_data[
                "hold_id"
            ],
            customer=request.user,
            status="ACTIVE",
        )

        cart = self._cart()

        add_booking_hold(
            cart=cart,
            hold=hold,
        )

        return response.Response(
            CartSerializer(
                cart,
                context={
                    "request": request,
                },
            ).data
        )

    @decorators.action(
        detail=False,
        methods=["post"],
        url_path="add-rental",
    )
    def add_rental_item(
        self,
        request,
    ):
        serializer = HoldSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        hold = get_object_or_404(
            RentalHold,
            pk=serializer.validated_data[
                "hold_id"
            ],
            customer=request.user,
            status="ACTIVE",
        )

        cart = self._cart()

        add_rental_hold(
            cart=cart,
            hold=hold,
        )

        return response.Response(
            CartSerializer(
                cart,
                context={
                    "request": request,
                },
            ).data
        )

    @decorators.action(
        detail=False,
        methods=["post"],
        url_path="add-digital",
    )
    def add_digital_item(
        self,
        request,
    ):
        serializer = (
            DigitalProductCartSerializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        digital_product = (
            get_object_or_404(
                DigitalProduct.objects
                .select_related(
                    "offering"
                ),
                pk=(
                    serializer
                    .validated_data[
                        "digital_product_id"
                    ]
                ),
                offering__status=(
                    "ACTIVE"
                ),
            )
        )

        cart = self._cart()

        add_digital_product(
            cart=cart,
            digital_product=(
                digital_product
            ),
        )

        return response.Response(
            CartSerializer(
                cart,
                context={
                    "request": request,
                },
            ).data
        )

    @decorators.action(
        detail=False,
        methods=["post"],
        url_path="add-quote",
    )
    def add_quote_item(
        self,
        request,
    ):
        serializer = QuoteCartSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        quote = get_object_or_404(
            Quote.objects.select_related(
                "quote_request__customer"
            ),
            pk=serializer.validated_data[
                "quote_id"
            ],
            quote_request__customer=(
                request.user
            ),
            status="ACCEPTED",
        )

        cart = self._cart()

        add_quote(
            cart=cart,
            quote=quote,
        )

        return response.Response(
            CartSerializer(
                cart,
                context={
                    "request": request,
                },
            ).data
        )

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="item_id",
                type=OpenApiTypes.UUID,
                location=(
                    OpenApiParameter.PATH
                ),
                required=True,
            ),
        ],
    )
    @decorators.action(
        detail=False,
        methods=["patch"],
        url_path=(
            r"items/"
            r"(?P<item_id>[^/.]+)"
        ),
    )
    def update_item(
        self,
        request,
        item_id=None,
    ):
        serializer = (
            UpdateCartItemSerializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        cart = self._cart()

        item = get_object_or_404(
            CartItem,
            pk=item_id,
            cart=cart,
        )

        try:
            set_cart_item_quantity(
                cart=cart,
                item=item,
                quantity=(
                    serializer
                    .validated_data[
                        "quantity"
                    ]
                ),
            )

        except (
            ValueError,
            InsufficientStock,
        ) as exc:
            raise ValidationError(
                {
                    "quantity": str(exc)
                }
            ) from exc

        cart.refresh_from_db()

        return response.Response(
            CartSerializer(
                cart,
                context={
                    "request": request,
                },
            ).data
        )

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="item_id",
                type=OpenApiTypes.UUID,
                location=(
                    OpenApiParameter.PATH
                ),
                required=True,
            ),
        ],
    )
    @decorators.action(
        detail=False,
        methods=["delete"],
        url_path=(
            r"items/"
            r"(?P<item_id>[^/.]+)/"
            r"remove"
        ),
    )
    def remove_item(
        self,
        request,
        item_id=None,
    ):
        cart = self._cart()

        item = get_object_or_404(
            CartItem,
            pk=item_id,
            cart=cart,
        )

        remove_cart_item(
            cart=cart,
            item=item,
        )

        cart.refresh_from_db()

        return response.Response(
            CartSerializer(
                cart,
                context={
                    "request": request,
                },
            ).data
        )

    @decorators.action(
        detail=False,
        methods=["get"],
        url_path="shipping-options",
    )
    def shipping_options(
        self,
        request,
    ):
        cart = self._cart()

        store_ids = (
            cart.items
            .filter(
                item_type=(
                    CartItem.ItemType
                    .PHYSICAL_PRODUCT
                )
            )
            .values_list(
                "offering__store_id",
                flat=True,
            )
            .distinct()
        )

        methods = (
            ShippingMethod.objects
            .filter(
                store_id__in=store_ids,
                is_active=True,
            )
            .select_related(
                "store"
            )
        )

        data = []

        for method in methods:
            data.append(
                {
                    "id": str(
                        method.id
                    ),
                    "store_id": str(
                        method.store_id
                    ),
                    "store_name": (
                        method.store.name
                    ),
                    "name": method.name,
                    "code": method.code,
                    "provider": (
                        method.provider
                    ),
                    "flat_rate": str(
                        method.flat_rate
                    ),
                    "free_shipping_threshold": (
                        str(
                            method
                            .free_shipping_threshold
                        )
                        if (
                            method
                            .free_shipping_threshold
                            is not None
                        )
                        else None
                    ),
                }
            )

        return response.Response(
            data
        )

    @decorators.action(
        detail=False,
        methods=["post"],
        url_path="select-shipping",
    )
    def select_shipping(
        self,
        request,
    ):
        serializer = (
            ShippingSelectionSerializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        cart = self._cart()

        store_id = (
            serializer.validated_data[
                "store_id"
            ]
        )

        shipping_method_id = (
            serializer.validated_data[
                "shipping_method_id"
            ]
        )

        method = get_object_or_404(
            ShippingMethod,
            pk=shipping_method_id,
            store_id=store_id,
            is_active=True,
        )

        belongs_to_cart = (
            cart.items
            .filter(
                offering__store_id=(
                    store_id
                ),
                item_type=(
                    CartItem.ItemType
                    .PHYSICAL_PRODUCT
                ),
            )
            .exists()
        )

        if not belongs_to_cart:
            raise ValidationError(
                {
                    "store_id": (
                        "This store is not "
                        "in the cart."
                    )
                }
            )

        (
            CartShippingSelection.objects
            .update_or_create(
                cart=cart,
                store_id=store_id,
                defaults={
                    "shipping_method": (
                        method
                    ),
                },
            )
        )

        return response.Response(
            {
                "selected": True,
                "shipping_method_id": (
                    str(method.id)
                ),
            }
        )