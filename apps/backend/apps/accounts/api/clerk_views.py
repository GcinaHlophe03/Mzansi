from django.db import IntegrityError, transaction
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions, permissions, serializers
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from apps.accounts.api.serializers import UserSerializer
from apps.accounts.clerk_auth import get_clerk_profile, require_active, verified_session
from apps.accounts.models import User
from apps.accounts.services.jwt_service import revoke_all_user_refresh_tokens
from apps.accounts.services.onboarding_email import send_account_welcome


class ClerkLinkSerializer(serializers.Serializer):
    legacy_password = serializers.CharField(required=False, write_only=True, trim_whitespace=False, max_length=128)


class ClerkLinkThrottle(SimpleRateThrottle):
    scope = "clerk_link"

    def get_rate(self):
        return self.THROTTLE_RATES.get(self.scope, "20/hour")

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": request.clerk_link_subject}


class ClerkLinkView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = []

    def get_authenticate_header(self, request):
        return "Bearer"

    @extend_schema(request=ClerkLinkSerializer, responses={200: UserSerializer})
    def post(self, request):
        claims = verified_session(request)
        subject = claims["sub"]
        existing = User.objects.filter(clerk_subject=subject).first()
        if existing:
            require_active(existing)
            return Response(UserSerializer(existing).data)
        body = ClerkLinkSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        request.clerk_link_subject = subject
        throttle = ClerkLinkThrottle()
        if not throttle.allow_request(request, self):
            self.throttled(request, throttle.wait())
        profile, email = get_clerk_profile(subject)
        try:
            with transaction.atomic():
                user = User.objects.select_for_update().filter(email__iexact=email).first()
                if user is not None:
                    require_active(user)
                    if user.clerk_subject and user.clerk_subject != subject:
                        raise exceptions.PermissionDenied("This account already has a different sign-in identity.")
                    if not user.clerk_subject and not user.check_password(body.validated_data.get("legacy_password", "")):
                        return Response(
                            {"code": "existing_account", "detail": "Enter your existing Mzansi password to link this account."},
                            status=409,
                        )
                    user.clerk_subject = subject
                    user.email_verified = True
                    user.save(update_fields=["clerk_subject", "email_verified"])
                    revoke_all_user_refresh_tokens(user=user)
                else:
                    metadata = profile.get("unsafe_metadata")
                    business = isinstance(metadata, dict) and metadata.get("mzansiBusinessSignup") is True
                    user = User.objects.create_user(
                        email=email,
                        clerk_subject=subject,
                        email_verified=True,
                        business_signup=business,
                        first_name=(profile.get("first_name") or "")[:150],
                        last_name=(profile.get("last_name") or "")[:150],
                    )
                    send_account_welcome(user, business=business)
        except IntegrityError:
            user = User.objects.filter(clerk_subject=subject).first()
            if user is None:
                raise exceptions.ValidationError("The account changed while connecting. Try again.")
        require_active(user)
        return Response(UserSerializer(user).data)
