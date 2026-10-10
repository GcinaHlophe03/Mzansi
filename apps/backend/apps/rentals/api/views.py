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
    ORDER_MANAGEMENT_ROLES,
    accessible_vendor_ids,
    user_has_vendor_role,
)
from apps.rentals.api.serializers import (
    RentalEvidenceDownloadSerializer,
    RentalEvidenceSerializer,
    RentalEvidenceUploadSerializer,
)
from apps.rentals.models import (
    RentalConditionEvidence,
    RentalReservation,
)
from apps.rentals.services.evidence_service import (
    rental_evidence_download_url,
    upload_rental_evidence,
)


class CustomerRentalEvidenceView(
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
        RentalEvidenceUploadSerializer
    )

    def _reservation(
        self,
    ):
        return get_object_or_404(
            RentalReservation.objects
            .select_related(
                "customer",
                "rental",
                "rental__offering",
                "rental__offering__store",
            ),
            pk=(
                self.kwargs[
                    "reservation_id"
                ]
            ),
            customer=self.request.user,
        )

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        reservation = (
            self._reservation()
        )

        evidence = (
            reservation
            .condition_evidence
            .all()
        )

        return response.Response(
            RentalEvidenceSerializer(
                evidence,
                many=True,
            ).data
        )

    def post(
        self,
        request,
        *args,
        **kwargs,
    ):
        reservation = (
            self._reservation()
        )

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
            evidence = (
                upload_rental_evidence(
                    reservation=reservation,
                    evidence_type=(
                        data[
                            "evidence_type"
                        ]
                    ),
                    file=data["file"],
                    user=request.user,
                    note=data.get(
                        "note",
                        "",
                    ),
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
            RentalEvidenceSerializer(
                evidence
            ).data,
            status=(
                status.HTTP_201_CREATED
            ),
        )


class CustomerRentalEvidenceDownloadView(
    generics.GenericAPIView
):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        RentalEvidenceDownloadSerializer
    )

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        reservation = get_object_or_404(
            RentalReservation,
            pk=(
                self.kwargs[
                    "reservation_id"
                ]
            ),
            customer=request.user,
        )

        evidence = get_object_or_404(
            RentalConditionEvidence,
            pk=(
                self.kwargs[
                    "evidence_id"
                ]
            ),
            reservation=reservation,
        )

        try:
            url = (
                rental_evidence_download_url(
                    evidence=evidence,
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


class SellerRentalEvidenceView(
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
        RentalEvidenceUploadSerializer
    )

    def _reservation(
        self,
    ):
        reservation = get_object_or_404(
            RentalReservation.objects
            .select_related(
                "customer",
                "rental",
                "rental__offering",
                "rental__offering__store",
            ),
            pk=(
                self.kwargs[
                    "reservation_id"
                ]
            ),
            rental__offering__store__vendor_id__in=(
                accessible_vendor_ids(
                    self.request.user
                )
            ),
        )

        vendor_id = (
            reservation
            .rental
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
                    "You cannot manage rental "
                    "evidence for this vendor."
                )
            )

        return reservation

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        reservation = (
            self._reservation()
        )

        evidence = (
            reservation
            .condition_evidence
            .all()
        )

        return response.Response(
            RentalEvidenceSerializer(
                evidence,
                many=True,
            ).data
        )

    def post(
        self,
        request,
        *args,
        **kwargs,
    ):
        reservation = (
            self._reservation()
        )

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
            evidence = (
                upload_rental_evidence(
                    reservation=reservation,
                    evidence_type=(
                        data[
                            "evidence_type"
                        ]
                    ),
                    file=data["file"],
                    user=request.user,
                    note=data.get(
                        "note",
                        "",
                    ),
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
            RentalEvidenceSerializer(
                evidence
            ).data,
            status=(
                status.HTTP_201_CREATED
            ),
        )


class SellerRentalEvidenceDownloadView(
    SellerRentalEvidenceView
):
    serializer_class = (
        RentalEvidenceDownloadSerializer
    )

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        reservation = (
            self._reservation()
        )

        evidence = get_object_or_404(
            RentalConditionEvidence,
            pk=(
                self.kwargs[
                    "evidence_id"
                ]
            ),
            reservation=reservation,
        )

        try:
            url = (
                rental_evidence_download_url(
                    evidence=evidence,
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