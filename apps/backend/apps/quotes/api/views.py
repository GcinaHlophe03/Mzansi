from django.shortcuts import (
    get_object_or_404,
)

from drf_spectacular.utils import (
    extend_schema,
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
    ORDER_MANAGEMENT_ROLES,
    accessible_vendor_ids,
    user_has_vendor_role,
)
from apps.quotes.api.serializers import (
    QuoteAttachmentDownloadSerializer,
    QuoteAttachmentUploadSerializer,
    QuoteRequestAttachmentSerializer,
)
from apps.quotes.models import (
    QuoteRequest,
    QuoteRequestAttachment,
)
from apps.quotes.services.attachment_service import (
    quote_attachment_download_url,
    upload_quote_attachment,
)


class CustomerQuoteAttachmentListCreateView(
    generics.GenericAPIView
):
    queryset = QuoteRequestAttachment.objects.none()
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    parser_classes = [
        parsers.MultiPartParser,
        parsers.FormParser,
    ]

    serializer_class = (
        QuoteAttachmentUploadSerializer
    )

    def _quote_request(
        self,
    ):
        return get_object_or_404(
            QuoteRequest.objects
            .select_related(
                "customer",
                "service",
                "service__offering",
                "service__offering__store",
            ),
            pk=(
                self.kwargs[
                    "quote_request_id"
                ]
            ),
            customer=(
                self.request.user
            ),
        )

    @extend_schema(
        responses={
            200: (
                QuoteRequestAttachmentSerializer(
                    many=True
                )
            ),
        }
    )
    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        quote_request = (
            self._quote_request()
        )

        attachments = (
            quote_request
            .attachments
            .all()
            .order_by(
                "created_at"
            )
        )

        return response.Response(
            QuoteRequestAttachmentSerializer(
                attachments,
                many=True,
            ).data
        )

    @extend_schema(
        request=(
            QuoteAttachmentUploadSerializer
        ),
        responses={
            201: (
                QuoteRequestAttachmentSerializer
            ),
        },
    )
    def post(
        self,
        request,
        *args,
        **kwargs,
    ):
        quote_request = (
            self._quote_request()
        )

        serializer = (
            self.get_serializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        try:
            attachment = (
                upload_quote_attachment(
                    quote_request=(
                        quote_request
                    ),
                    file=(
                        serializer
                        .validated_data[
                            "file"
                        ]
                    ),
                    user=request.user,
                )
            )

        except PermissionError as exc:
            raise PermissionDenied(
                str(exc)
            ) from exc

        except ValueError as exc:
            raise ValidationError(
                {
                    "file": str(exc),
                }
            ) from exc

        return response.Response(
            QuoteRequestAttachmentSerializer(
                attachment
            ).data,
            status=(
                status.HTTP_201_CREATED
            ),
        )


class CustomerQuoteAttachmentDownloadView(
    generics.GenericAPIView
):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        QuoteAttachmentDownloadSerializer
    )

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        quote_request = get_object_or_404(
            QuoteRequest,
            pk=(
                self.kwargs[
                    "quote_request_id"
                ]
            ),
            customer=request.user,
        )

        attachment = get_object_or_404(
            QuoteRequestAttachment,
            pk=(
                self.kwargs[
                    "attachment_id"
                ]
            ),
            quote_request=quote_request,
        )

        try:
            url = (
                quote_attachment_download_url(
                    attachment=attachment,
                    user=request.user,
                    expires=300,
                )
            )

        except PermissionError as exc:
            raise PermissionDenied(
                str(exc)
            ) from exc

        return response.Response(
            {
                "url": url,
                "expires_in": 300,
            }
        )


class SellerQuoteAttachmentListView(
    generics.GenericAPIView
):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        QuoteRequestAttachmentSerializer
    )

    def _quote_request(
        self,
    ):
        quote_request = get_object_or_404(
    QuoteRequest.objects
    .select_related(
        "service",
        "service__offering",
        "service__offering__store",
    ),
    pk=(
        self.kwargs[
            "quote_request_id"
        ]
    ),
    service__offering__store__vendor_id__in=(
        accessible_vendor_ids(
            self.request.user
        )
    ),
)

        vendor_id = (
            quote_request
            .service
            .offering
            .store
            .vendor_id
        )

        if not user_has_vendor_role(
            user=self.request.user,
            vendor_id=vendor_id,
            roles=(
                ORDER_MANAGEMENT_ROLES
            ),
        ):
            raise PermissionDenied(
                (
                    "You cannot access quote "
                    "attachments for this vendor."
                )
            )

        return quote_request

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        quote_request = (
            self._quote_request()
        )

        attachments = (
            quote_request
            .attachments
            .all()
            .order_by(
                "created_at"
            )
        )

        return response.Response(
            QuoteRequestAttachmentSerializer(
                attachments,
                many=True,
            ).data
        )


class SellerQuoteAttachmentDownloadView(
    SellerQuoteAttachmentListView
):
    serializer_class = (
        QuoteAttachmentDownloadSerializer
    )

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        quote_request = (
            self._quote_request()
        )

        attachment = get_object_or_404(
            QuoteRequestAttachment,
            pk=(
                self.kwargs[
                    "attachment_id"
                ]
            ),
            quote_request=quote_request,
        )

        try:
            url = (
                quote_attachment_download_url(
                    attachment=attachment,
                    user=request.user,
                    expires=300,
                )
            )

        except PermissionError as exc:
            raise PermissionDenied(
                str(exc)
            ) from exc

        return response.Response(
            {
                "url": url,
                "expires_in": 300,
            }
        )