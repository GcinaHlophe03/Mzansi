from rest_framework import (
    permissions,
    viewsets,
)

from apps.orders.api.serializers import (
    OrderSerializer,
)
from apps.orders.models import Order


class CustomerOrderViewSet(
    viewsets.ReadOnlyModelViewSet
):
    # Gives schema generation a model without
    # evaluating a customer-specific queryset.
    queryset = Order.objects.none()

    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        OrderSerializer
    )

    def get_queryset(
        self,
    ):
        return (
            Order.objects
            .filter(
                customer=self.request.user
            )
            .prefetch_related(
                "seller_orders",
                "seller_orders__items",
            )
            .order_by(
                "-placed_at"
            )
        )