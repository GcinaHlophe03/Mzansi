from rest_framework import (
    permissions,
    viewsets,
)

from apps.catalog.api.serializers import (
    CategorySerializer,
)
from apps.catalog.models import Category


class PublicCategoryViewSet(
    viewsets.ReadOnlyModelViewSet
):
    permission_classes = [
        permissions.AllowAny,
    ]

    serializer_class = (
        CategorySerializer
    )

    lookup_field = "slug"

    def get_queryset(
        self,
    ):
        return (
            Category.objects
            .filter(
                is_active=True
            )
            .select_related(
                "parent"
            )
        )