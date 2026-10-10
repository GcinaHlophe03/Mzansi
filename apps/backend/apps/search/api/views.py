from decimal import (
    Decimal,
    InvalidOperation,
)

from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiTypes,
    extend_schema,
)

from rest_framework import permissions
from rest_framework.exceptions import (
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.offerings.api.serializers import (
    PublicOfferingSerializer,
)
from apps.search.services.search_service import (
    search_offerings,
)


def parse_decimal(
    value,
    field_name,
):
    if value in (
        None,
        "",
    ):
        return None

    try:
        return Decimal(value)

    except InvalidOperation as exc:
        raise ValidationError(
            {
                field_name: (
                    "Must be a valid decimal."
                )
            }
        ) from exc


class OfferingSearchView(APIView):
    permission_classes = [
        permissions.AllowAny,
    ]

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="q",
                type=OpenApiTypes.STR,
                location=(
                    OpenApiParameter.QUERY
                ),
                required=False,
                description=(
                    "Search text."
                ),
            ),
            OpenApiParameter(
                name="type",
                type=OpenApiTypes.STR,
                location=(
                    OpenApiParameter.QUERY
                ),
                required=False,
                description=(
                    "Offering type filter."
                ),
            ),
            OpenApiParameter(
                name="min_price",
                type=OpenApiTypes.DECIMAL,
                location=(
                    OpenApiParameter.QUERY
                ),
                required=False,
            ),
            OpenApiParameter(
                name="max_price",
                type=OpenApiTypes.DECIMAL,
                location=(
                    OpenApiParameter.QUERY
                ),
                required=False,
            ),
            OpenApiParameter(
                name="ordering",
                type=OpenApiTypes.STR,
                location=(
                    OpenApiParameter.QUERY
                ),
                required=False,
                description=(
                    "Result ordering. "
                    "Defaults to relevance."
                ),
            ),
        ],
        responses={
            200: PublicOfferingSerializer(
                many=True
            ),
        },
    )
    def get(
        self,
        request,
    ):
        min_price = parse_decimal(
            request.query_params.get(
                "min_price"
            ),
            "min_price",
        )

        max_price = parse_decimal(
            request.query_params.get(
                "max_price"
            ),
            "max_price",
        )

        if (
            min_price is not None
            and max_price is not None
            and min_price > max_price
        ):
            raise ValidationError(
                {
                    "max_price": (
                        "Must be greater than "
                        "or equal to min_price."
                    )
                }
            )

        queryset = search_offerings(
            query=(
                request.query_params.get(
                    "q",
                    "",
                )
            ),
            offering_type=(
                request.query_params.get(
                    "type"
                )
            ),
            min_price=min_price,
            max_price=max_price,
            ordering=(
                request.query_params.get(
                    "ordering",
                    "relevance",
                )
            ),
            user=(
                request.user
                if (
                    request.user
                    .is_authenticated
                )
                else None
            ),
        )

        serializer = (
            PublicOfferingSerializer(
                queryset[:50],
                many=True,
                context={
                    "request": request,
                },
            )
        )

        return Response(
            serializer.data
        )