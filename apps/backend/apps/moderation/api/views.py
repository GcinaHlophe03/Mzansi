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
    user_has_vendor_role,
)
from apps.moderation.api.serializers import (
    DisputeEvidenceSerializer,
    EvidenceDownloadSerializer,
    EvidenceUploadSerializer,
    ReportEvidenceSerializer,
)
from apps.moderation.models import (
    Dispute,
    DisputeEvidence,
    Report,
    ReportEvidence,
)
from apps.moderation.services.evidence_service import (
    dispute_evidence_download_url,
    report_evidence_download_url,
    upload_dispute_evidence,
    upload_report_evidence,
)


class CustomerDisputeEvidenceView(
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
        EvidenceUploadSerializer
    )

    def _dispute(self):
        return get_object_or_404(
            Dispute,
            pk=(
                self.kwargs[
                    "dispute_id"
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
        dispute = self._dispute()

        evidence = (
            dispute.evidence
            .filter(
                visibility=(
                    DisputeEvidence
                    .Visibility
                    .PARTIES
                )
            )
        )

        return response.Response(
            DisputeEvidenceSerializer(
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
        dispute = self._dispute()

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
                upload_dispute_evidence(
                    dispute=dispute,
                    user=request.user,
                    description=data.get(
                        "description",
                        "",
                    ),
                    file=data.get(
                        "file"
                    ),
                )
            )

        except PermissionError as exc:
            raise PermissionDenied(
                str(exc)
            ) from exc

        except ValueError as exc:
            raise ValidationError(
                str(exc)
            ) from exc

        return response.Response(
            DisputeEvidenceSerializer(
                evidence
            ).data,
            status=(
                status.HTTP_201_CREATED
            ),
        )


class CustomerDisputeEvidenceDownloadView(
    generics.GenericAPIView
):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        EvidenceDownloadSerializer
    )

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        dispute = get_object_or_404(
            Dispute,
            pk=(
                self.kwargs[
                    "dispute_id"
                ]
            ),
            customer=request.user,
        )

        evidence = get_object_or_404(
            DisputeEvidence,
            pk=(
                self.kwargs[
                    "evidence_id"
                ]
            ),
            dispute=dispute,
            visibility=(
                DisputeEvidence
                .Visibility
                .PARTIES
            ),
        )

        try:
            url = (
                dispute_evidence_download_url(
                    evidence=evidence,
                    user=request.user,
                    expires=300,
                )
            )

        except PermissionError as exc:
            raise PermissionDenied(
                str(exc)
            ) from exc

        except ValueError as exc:
            raise ValidationError(
                str(exc)
            ) from exc

        return response.Response(
            {
                "url": url,
                "expires_in": 300,
            }
        )


class SellerDisputeEvidenceView(
    CustomerDisputeEvidenceView
):
    def _dispute(self):
        dispute = get_object_or_404(
            Dispute,
            pk=(
                self.kwargs[
                    "dispute_id"
                ]
            ),
        )

        if not user_has_vendor_role(
            user=self.request.user,
            vendor_id=(
                dispute.vendor_id
            ),
            roles=(
                ORDER_MANAGEMENT_ROLES
            ),
        ):
            raise PermissionDenied(
                (
                    "You cannot access disputes "
                    "for this vendor."
                )
            )

        return dispute


class SellerDisputeEvidenceDownloadView(
    generics.GenericAPIView
):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        EvidenceDownloadSerializer
    )

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        dispute = get_object_or_404(
            Dispute,
            pk=(
                self.kwargs[
                    "dispute_id"
                ]
            ),
        )

        if not user_has_vendor_role(
            user=request.user,
            vendor_id=dispute.vendor_id,
            roles=(
                ORDER_MANAGEMENT_ROLES
            ),
        ):
            raise PermissionDenied(
                (
                    "You cannot access disputes "
                    "for this vendor."
                )
            )

        evidence = get_object_or_404(
            DisputeEvidence,
            pk=(
                self.kwargs[
                    "evidence_id"
                ]
            ),
            dispute=dispute,
            visibility=(
                DisputeEvidence
                .Visibility
                .PARTIES
            ),
        )

        try:
            url = (
                dispute_evidence_download_url(
                    evidence=evidence,
                    user=request.user,
                    expires=300,
                )
            )

        except PermissionError as exc:
            raise PermissionDenied(
                str(exc)
            ) from exc

        except ValueError as exc:
            raise ValidationError(
                str(exc)
            ) from exc

        return response.Response(
            {
                "url": url,
                "expires_in": 300,
            }
        )


class ReporterEvidenceView(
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
        EvidenceUploadSerializer
    )

    def _report(self):
        return get_object_or_404(
            Report,
            pk=(
                self.kwargs[
                    "report_id"
                ]
            ),
            reporter=self.request.user,
        )

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        report = self._report()

        return response.Response(
            ReportEvidenceSerializer(
                report.evidence.all(),
                many=True,
            ).data
        )

    def post(
        self,
        request,
        *args,
        **kwargs,
    ):
        report = self._report()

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
                upload_report_evidence(
                    report=report,
                    user=request.user,
                    description=data.get(
                        "description",
                        "",
                    ),
                    file=data.get(
                        "file"
                    ),
                )
            )

        except PermissionError as exc:
            raise PermissionDenied(
                str(exc)
            ) from exc

        except ValueError as exc:
            raise ValidationError(
                str(exc)
            ) from exc

        return response.Response(
            ReportEvidenceSerializer(
                evidence
            ).data,
            status=(
                status.HTTP_201_CREATED
            ),
        )


class ReporterEvidenceDownloadView(
    generics.GenericAPIView
):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    serializer_class = (
        EvidenceDownloadSerializer
    )

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        report = get_object_or_404(
            Report,
            pk=(
                self.kwargs[
                    "report_id"
                ]
            ),
            reporter=request.user,
        )

        evidence = get_object_or_404(
            ReportEvidence,
            pk=(
                self.kwargs[
                    "evidence_id"
                ]
            ),
            report=report,
        )

        try:
            url = (
                report_evidence_download_url(
                    evidence=evidence,
                    user=request.user,
                    expires=300,
                )
            )

        except PermissionError as exc:
            raise PermissionDenied(
                str(exc)
            ) from exc

        except ValueError as exc:
            raise ValidationError(
                str(exc)
            ) from exc

        return response.Response(
            {
                "url": url,
                "expires_in": 300,
            }
        )