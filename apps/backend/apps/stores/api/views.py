from rest_framework import (
    permissions,
    viewsets,
)

from apps.stores.api.serializers import (
    PublicStoreSerializer,
)
from apps.stores.models import Store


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

    def get_queryset(
        self,
    ):
        return (
            Store.objects
            .filter(
                status="ACTIVE",
                vendor__status="ACTIVE",
                vendor__verification_status=(
                    "VERIFIED"
                ),
            )
            .select_related(
                "vendor"
            )
        )