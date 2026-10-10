from django.shortcuts import (
    get_object_or_404,
)

from rest_framework import (
    generics,
    parsers,
    permissions,
    response,
    status,
)
from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from apps.api.permissions import (
    CATALOG_MANAGEMENT_ROLES,
    accessible_vendor_ids,
    user_has_vendor_role,
)
from apps.digital_goods.api.serializers import (
    DigitalAssetSerializer,
    DigitalAssetUploadSerializer,
    DigitalDownloadSerializer,
    DigitalEntitlementSerializer,
)
from apps.digital_goods.models import (
    DigitalAsset,
    DigitalEntitlement,
    DigitalProduct,
)
from apps.digital_goods.services.asset_service import (
    deactivate_digital_asset,
    issue_digital_download,
    upload_digital_asset,
)


class SellerDigitalAssetView(
    generics.GenericAPIView
):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    parser_classes = [
        parsers.MultiPartParser,
        parsers.FormParser,
    ]

    serializer_class = (
        DigitalAssetUploadSerializer
    )

    def _product(self):
        product = get_object_or_404(
            DigitalProduct.objects
            .select_related(
                "offering",
                "offering__store",
            ),
            pk=(
                self.kwargs[
                    "digital_product_id"
                ]
            ),
            offering__store__vendor_id__in=(
                accessible_vendor_ids(
                    self.request.user
                )
            ),
        )

        vendor_id = (
            product
            .offering
            .store
            .vendor_id
        )

        if not user_has_vendor_role(
            user=self.request.user,
            vendor_id=vendor_id,
            roles=(
                CATALOG_MANAGEMENT_ROLES
            ),
        ):
            raise PermissionDenied(
                (
                    "You cannot manage digital "
                    "assets for this vendor."
                )
            )

        return product

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        product = self._product()

        assets = (
            product.assets.all()
        )

        return response.Response(
            DigitalAssetSerializer(
                assets,
                many=True,
            ).data
        )

    def post(
        self,
        request,
        *args,
        **kwargs,
    ):
        product = self._product()

        serializer = (
            self.get_serializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        data = serializer.validated_data

        try:
            asset = upload_digital_asset(
                digital_product=product,
                file=data["file"],
                name=data["name"],
                sort_order=data.get(
                    "sort_order",
                    0,
                ),
            )

        except ValueError as exc:
            raise ValidationError(
                str(exc)
            ) from exc

        return response.Response(
            DigitalAssetSerializer(
                asset
            ).data,
            status=(
                status.HTTP_201_CREATED
            ),
        )


class SellerDigitalAssetDeactivateView(
    generics.GenericAPIView
):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        DigitalAssetSerializer
    )

    def post(
        self,
        request,
        *args,
        **kwargs,
    ):
        asset = get_object_or_404(
            DigitalAsset.objects
            .select_related(
                "digital_product",
                (
                    "digital_product"
                    "__offering"
                    "__store"
                ),
            ),
            pk=(
                self.kwargs[
                    "asset_id"
                ]
            ),
            digital_product_id=(
                self.kwargs[
                    "digital_product_id"
                ]
            ),
            digital_product__offering__store__vendor_id__in=(
                accessible_vendor_ids(
                    request.user
                )
            ),
        )

        vendor_id = (
            asset
            .digital_product
            .offering
            .store
            .vendor_id
        )

        if not user_has_vendor_role(
            user=request.user,
            vendor_id=vendor_id,
            roles=(
                CATALOG_MANAGEMENT_ROLES
            ),
        ):
            raise PermissionDenied(
                (
                    "You cannot manage digital "
                    "assets for this vendor."
                )
            )

        asset = deactivate_digital_asset(
            asset=asset
        )

        return response.Response(
            DigitalAssetSerializer(
                asset
            ).data
        )
    

    
class CustomerDigitalEntitlementListView(
    generics.ListAPIView
):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        DigitalEntitlementSerializer
    )

    queryset = (
        DigitalEntitlement.objects.none()
    )

    def get_queryset(self):
        if getattr(
            self,
            "swagger_fake_view",
            False,
        ):
            return (
                DigitalEntitlement.objects
                .none()
            )

        user = self.request.user

        if (
            not user
            or not user.is_authenticated
        ):
            return (
                DigitalEntitlement.objects
                .none()
            )

        return (
            DigitalEntitlement.objects
            .filter(
                customer=user
            )
            .select_related(
                "digital_product",
                (
                    "digital_product"
                    "__offering"
                ),
            )
            .order_by(
                "-granted_at"
            )
        )

class CustomerDigitalAssetListView(
    generics.GenericAPIView
):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        DigitalAssetSerializer
    )

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        entitlement = (
            get_object_or_404(
                DigitalEntitlement.objects
                .select_related(
                    "digital_product",
                ),
                pk=(
                    self.kwargs[
                        "entitlement_id"
                    ]
                ),
                customer=request.user,
            )
        )

        assets = (
            DigitalAsset.objects
            .filter(
                digital_product=(
                    entitlement
                    .digital_product
                ),
                is_active=True,
            )
        )

        return response.Response(
            DigitalAssetSerializer(
                assets,
                many=True,
            ).data
        )


class CustomerDigitalDownloadView(
    generics.GenericAPIView
):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        DigitalDownloadSerializer
    )

    def post(
        self,
        request,
        *args,
        **kwargs,
    ):
        try:
            result = (
                issue_digital_download(
                    entitlement_id=(
                        self.kwargs[
                            "entitlement_id"
                        ]
                    ),
                    asset_id=(
                        self.kwargs[
                            "asset_id"
                        ]
                    ),
                    customer=request.user,
                    expires=300,
                )
            )

        except (
            DigitalEntitlement
            .DoesNotExist
        ):
            # Do not reveal whether another
            # customer's entitlement exists.
            from rest_framework.exceptions import (
                NotFound,
            )

            raise NotFound()

        except DigitalAsset.DoesNotExist:
            from rest_framework.exceptions import (
                NotFound,
            )

            raise NotFound()

        except ValueError as exc:
            raise ValidationError(
                str(exc)
            ) from exc

        return response.Response(
            DigitalDownloadSerializer(
                result
            ).data
        )