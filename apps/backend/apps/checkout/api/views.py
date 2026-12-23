from django.shortcuts import (
    get_object_or_404,
)

from drf_spectacular.utils import extend_schema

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

from apps.carts.services.cart_service import (
    get_or_create_active_cart,
)
from apps.payments.providers.paystack import PaystackError
from apps.checkout.api.serializers import (
    CheckoutSessionSerializer,
    StartCheckoutSerializer,
)
from apps.checkout.models import (
    CheckoutSession,
)
from apps.checkout.services.checkout_service import (
    begin_checkout,
)


class CheckoutViewSet(
    viewsets.GenericViewSet
):
    queryset = (
        CheckoutSession.objects.none()
    )

    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        CheckoutSessionSerializer
    )

    def get_queryset(
        self,
    ):
        return (
            CheckoutSession.objects
            .filter(
                user=self.request.user
            )
            .select_related(
                "order"
            )
        )

    def retrieve(
        self,
        request,
        pk=None,
    ):
        session = get_object_or_404(
            self.get_queryset(),
            pk=pk,
        )

        serializer = (
            CheckoutSessionSerializer(
                session,
                context={
                    "request": request,
                },
            )
        )

        return response.Response(
            serializer.data
        )

    @extend_schema(request=StartCheckoutSerializer, responses={201: CheckoutSessionSerializer})
    @decorators.action(
        detail=False,
        methods=["post"],
        url_path="start",
    )
    def start(
        self,
        request,
    ):
        serializer = (
            StartCheckoutSerializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        cart = (
            get_or_create_active_cart(
                user=request.user
            )
        )

        data = (
            serializer.validated_data
        )

        try:
            session = begin_checkout(
                cart=cart,
                idempotency_key=(
                    data[
                        "idempotency_key"
                    ]
                ),
                shipping_address_snapshot=(
                    data[
                        "shipping_address"
                    ]
                ),
                billing_address_snapshot=(
                    data[
                        "billing_address"
                    ]
                ),
                coupon_code=(
                    data.get(
                        "coupon_code",
                        "",
                    )
                ),
                payment_provider=(
                    data[
                        "payment_provider"
                    ]
                ),
            )

        except PaystackError:
            return response.Response({"checkout": "Paystack is temporarily unavailable."}, status=503)
        except ValueError as exc:
            raise ValidationError(
                {
                    "checkout": str(exc)
                }
            ) from exc

        session = (
            CheckoutSession.objects
            .select_related(
                "order"
            )
            .get(
                pk=session.pk
            )
        )

        return response.Response(
            CheckoutSessionSerializer(
                session,
                context={
                    "request": request,
                },
            ).data,
            status=(
                status.HTTP_201_CREATED
            ),
        )