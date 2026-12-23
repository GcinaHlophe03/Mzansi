import logging

from botocore.exceptions import BotoCoreError, ClientError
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
    PermissionDenied,
    ValidationError,
)

from apps.api.permissions import (
    active_vendor_memberships,
)
from apps.vendor_onboarding.api.serializers import (
    SellerOnboardingApplicationSerializer,
    SellerVerificationDocumentSerializer,
    VerificationDocumentDownloadSerializer,
    VerificationDocumentUploadSerializer,
)
from apps.vendor_onboarding.exceptions import (
    VendorOnboardingPermissionDenied,
)
from apps.vendor_onboarding.models import (
    VendorOnboardingApplication,
    VendorVerificationDocument,
)
from apps.vendor_onboarding.services.document_service import (
    upload_verification_document,
    verification_document_download_url,
)
from apps.vendors.models import (
    VendorMembership,
)


logger = logging.getLogger(__name__)


ONBOARDING_MANAGEMENT_ROLES = (
    VendorMembership.Role.OWNER,
    VendorMembership.Role.ADMIN,
)


class SellerOnboardingApplicationViewSet(
    viewsets.ReadOnlyModelViewSet
):
    queryset = (
        VendorOnboardingApplication
        .objects
        .none()
    )

    serializer_class = (
        SellerOnboardingApplicationSerializer
    )

    permission_classes = [
        permissions.IsAuthenticated,
    ]

    filterset_fields = [
        "vendor",
        "status",
        "is_current",
    ]

    def get_queryset(
        self,
    ):
        vendor_ids = (
            active_vendor_memberships(
                self.request.user
            )
            .filter(
                role__in=(
                    ONBOARDING_MANAGEMENT_ROLES
                )
            )
            .values_list(
                "vendor_id",
                flat=True,
            )
        )

        return (
            VendorOnboardingApplication
            .objects
            .filter(
                vendor_id__in=(
                    vendor_ids
                )
            )
            .select_related(
                "vendor",
                "created_by",
            )
            .prefetch_related(
                "documents"
            )
            .order_by(
                "-created_at"
            )
        )

    @extend_schema(
        methods=[
            "GET",
        ],
        responses={
            200: (
                SellerVerificationDocumentSerializer(
                    many=True
                )
            ),
        },
    )
    @extend_schema(
        methods=[
            "POST",
        ],
        request=(
            VerificationDocumentUploadSerializer
        ),
        responses={
            201: (
                SellerVerificationDocumentSerializer
            ),
        },
    )
    @decorators.action(
        detail=True,
        methods=[
            "get",
            "post",
        ],
        url_path="documents",
        parser_classes=[
            parsers.MultiPartParser,
            parsers.FormParser,
        ],
    )
    def documents(
        self,
        request,
        pk=None,
    ):
        application = (
            self.get_object()
        )

        if request.method == "GET":
            documents = (
                application
                .documents
                .all()
                .order_by(
                    "-created_at"
                )
            )

            return response.Response(
                SellerVerificationDocumentSerializer(
                    documents,
                    many=True,
                    context={
                        "request": request,
                    },
                ).data
            )

        serializer = (
            VerificationDocumentUploadSerializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        data = (
            serializer.validated_data
        )

        try:
            document = (
                upload_verification_document(
                    application=application,
                    document_type=(
                        data[
                            "document_type"
                        ]
                    ),
                    file=data["file"],
                    uploaded_by=(
                        request.user
                    ),
                    expiry_date=data.get(
                        "expiry_date"
                    ),
                )
            )

        except (
            VendorOnboardingPermissionDenied
        ) as exc:
            raise PermissionDenied(
                str(exc)
            ) from exc

        except (BotoCoreError, ClientError, OSError) as exc:
            code = exc.response.get("Error", {}).get("Code", "") if isinstance(exc, ClientError) else ""
            logger.warning("Private verification document storage unavailable (%s, code=%s)", type(exc).__name__, code)
            return response.Response(
                {"detail": "Private document uploads are temporarily unavailable. You can retry from your draft."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        except DjangoValidationError as exc:
            raise ValidationError({"file": exc.messages}) from exc

        except ValueError as exc:
            raise ValidationError(
                {
                    "file": str(exc),
                }
            ) from exc

        return response.Response(
            SellerVerificationDocumentSerializer(
                document,
                context={
                    "request": request,
                },
            ).data,
            status=(
                status.HTTP_201_CREATED
            ),
        )

    @extend_schema(
        parameters=[OpenApiParameter("document_id", OpenApiTypes.UUID, OpenApiParameter.PATH)],
        responses={
            200: (
                VerificationDocumentDownloadSerializer
            ),
        },
    )
    @decorators.action(
        detail=True,
        methods=[
            "get",
        ],
        url_path=(
            r"documents/"
            r"(?P<document_id>[^/.]+)/"
            r"download"
        ),
    )
    def download_document(
        self,
        request,
        pk=None,
        document_id=None,
    ):
        application = (
            self.get_object()
        )

        document = get_object_or_404(
            VendorVerificationDocument,
            pk=document_id,
            application=application,
        )

        try:
            url = (
                verification_document_download_url(
                    document=document,
                    user=request.user,
                    expires=300,
                )
            )

        except (
            VendorOnboardingPermissionDenied
        ) as exc:
            raise PermissionDenied(
                str(exc)
            ) from exc

        except ValueError as exc:
            raise ValidationError(
                {
                    "document": str(exc),
                }
            ) from exc

        return response.Response(
            {
                "url": url,
                "expires_in": 300,
            }
        )