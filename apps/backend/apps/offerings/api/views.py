from rest_framework import (
    permissions,
    viewsets,
)

from apps.offerings.api.serializers import (
    PublicOfferingSerializer,
)
from apps.offerings.models import (
    Offering,
)


class PublicOfferingViewSet(
    viewsets.ReadOnlyModelViewSet
):
    permission_classes = [
        permissions.AllowAny,
    ]

    serializer_class = (
        PublicOfferingSerializer
    )

    filterset_fields = [
        "offering_type",
        "category",
        "store",
    ]

    def get_queryset(
        self,
    ):
        return (
            Offering.objects
            .filter(
                status="ACTIVE",
                store__status="ACTIVE",
                store__vendor__status=(
                    "ACTIVE"
                ),
                store__vendor__verification_status=(
                    "VERIFIED"
                ),
                category__is_active=True,
                moderation_status__in=[
                    "NOT_REQUIRED",
                    "APPROVED",
                ],
            )
            .select_related(
                "store",
                "store__vendor",
                "category",
            )
            .prefetch_related(
                "media"
            )
        )