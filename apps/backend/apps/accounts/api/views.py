from django.utils import timezone
from django.contrib.auth import authenticate
from django.db import transaction

from drf_spectacular.utils import extend_schema

from rest_framework import (
    permissions,
    status,
)
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.serializers import (
    LoginResponseSerializer,
    LoginSerializer,
    LogoutSerializer,
    PasswordChangeResponseSerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmResponseSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestResponseSerializer,
    PasswordResetRequestSerializer,
    ProfileUpdateSerializer,
    RefreshSerializer,
    RegisterResponseSerializer,
    RegisterSerializer,
    TokenPairSerializer,
    UserSerializer,
    VerifyEmailResponseSerializer,
    VerifyEmailSerializer,
)
from apps.accounts.models import (
    AccountActionToken,
    SecurityEvent,
    User,
)
from apps.accounts.services.account_token_service import (
    consume_action_token,
)
from apps.accounts.services.jwt_service import (
    InvalidRefreshToken,
    create_token_pair,
    revoke_all_user_refresh_tokens,
    revoke_refresh_token,
    rotate_refresh_token,
)
from apps.accounts.services.onboarding_email import send_account_welcome
from apps.accounts.tasks import (
    send_email_verification,
    send_password_reset_email,
)


def get_client_ip(
    request,
):
    forwarded = request.META.get(
        "HTTP_X_FORWARDED_FOR"
    )

    if forwarded:
        return (
            forwarded
            .split(",")[0]
            .strip()
        )

    return request.META.get(
        "REMOTE_ADDR"
    )


def get_user_agent(
    request,
):
    return request.META.get(
        "HTTP_USER_AGENT",
        "",
    )[:500]


class RegisterView(APIView):
    throttle_scope = "register"
    permission_classes = [
        permissions.AllowAny,
    ]

    @extend_schema(
        request=RegisterSerializer,
        responses={
            201: RegisterResponseSerializer,
        },
    )
    @transaction.atomic
    def post(
        self,
        request,
    ):
        serializer = RegisterSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        data = serializer.validated_data

        user = User.objects.create_user(
            email=data["email"],
            terms_accepted_at=timezone.now(),
            business_signup=data["business_signup"],
            password=data["password"],
            first_name=data.get(
                "first_name",
                "",
            ),
            last_name=data.get(
                "last_name",
                "",
            ),
        )

        SecurityEvent.objects.create(
            user=user,
            event_type=(
                SecurityEvent
                .EventType
                .REGISTERED
            ),
            ip_address=get_client_ip(
                request
            ),
            user_agent=get_user_agent(
                request
            ),
        )

        user_id = str(user.id)

        transaction.on_commit(
            lambda: (
                send_email_verification
                .delay(user_id)
            )
        )

        return Response(
            {
                "user": (
                    UserSerializer(
                        user
                    ).data
                ),
                "message": (
                    "Account created."
                ),
            },
            status=(
                status
                .HTTP_201_CREATED
            ),
        )


class LoginView(APIView):
    throttle_scope = "login"
    permission_classes = [
        permissions.AllowAny,
    ]

    @extend_schema(
        request=LoginSerializer,
        responses={
            200: LoginResponseSerializer,
        },
    )
    def post(
        self,
        request,
    ):
        serializer = LoginSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        email = (
            serializer
            .validated_data[
                "email"
            ]
            .strip()
            .lower()
        )

        password = (
            serializer
            .validated_data[
                "password"
            ]
        )

        user = authenticate(
            request=request,
            email=email,
            password=password,
        )

        if user is None:
            SecurityEvent.objects.create(
                event_type=(
                    SecurityEvent
                    .EventType
                    .LOGIN_FAILED
                ),
                ip_address=get_client_ip(
                    request
                ),
                user_agent=get_user_agent(
                    request
                ),
                metadata={
                    "email": email,
                },
            )

            return Response(
                {
                    "detail": (
                        "Invalid email or "
                        "password."
                    )
                },
                status=(
                    status
                    .HTTP_401_UNAUTHORIZED
                ),
            )

        if not user.is_active:
            return Response(
                {
                    "detail": (
                        "Account is inactive."
                    )
                },
                status=(
                    status
                    .HTTP_403_FORBIDDEN
                ),
            )

        if (
            user.account_status
            != User.AccountStatus.ACTIVE
        ):
            return Response(
                {
                    "detail": (
                        "Account is restricted."
                    )
                },
                status=(
                    status
                    .HTTP_403_FORBIDDEN
                ),
            )

        if user.clerk_subject:
            return Response(
                {"detail": "Use Clerk sign-in for this account."},
                status=status.HTTP_403_FORBIDDEN,
            )

        tokens = create_token_pair(
            user=user,
            ip_address=get_client_ip(
                request
            ),
            user_agent=get_user_agent(
                request
            ),
        )

        SecurityEvent.objects.create(
            user=user,
            event_type=(
                SecurityEvent
                .EventType
                .LOGIN_SUCCESS
            ),
            ip_address=get_client_ip(
                request
            ),
            user_agent=get_user_agent(
                request
            ),
        )

        return Response(
            {
                **tokens,
                "user": (
                    UserSerializer(
                        user
                    ).data
                ),
            }
        )


class RefreshView(APIView):
    throttle_scope = "refresh"
    permission_classes = [
        permissions.AllowAny,
    ]

    @extend_schema(
        request=RefreshSerializer,
        responses={
            200: TokenPairSerializer,
        },
    )
    def post(
        self,
        request,
    ):
        serializer = RefreshSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        try:
            tokens = rotate_refresh_token(
                refresh_token=(
                    serializer
                    .validated_data[
                        "refresh"
                    ]
                ),
                ip_address=get_client_ip(
                    request
                ),
                user_agent=get_user_agent(
                    request
                ),
            )

        except InvalidRefreshToken:
            return Response(
                {
                    "detail": (
                        "Invalid refresh token."
                    )
                },
                status=(
                    status
                    .HTTP_401_UNAUTHORIZED
                ),
            )

        return Response(tokens)


class LogoutView(APIView):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    @extend_schema(
        request=LogoutSerializer,
        responses={
            204: None,
        },
    )
    def post(
        self,
        request,
    ):
        serializer = LogoutSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        revoke_refresh_token(
            refresh_token=(
                serializer
                .validated_data[
                    "refresh"
                ]
            )
        )

        SecurityEvent.objects.create(
            user=request.user,
            event_type=(
                SecurityEvent
                .EventType
                .LOGOUT
            ),
            ip_address=get_client_ip(
                request
            ),
            user_agent=get_user_agent(
                request
            ),
        )

        return Response(
            status=(
                status
                .HTTP_204_NO_CONTENT
            )
        )


class MeView(APIView):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    @extend_schema(
        responses={
            200: UserSerializer,
        },
    )
    def get(
        self,
        request,
    ):
        return Response(
            UserSerializer(
                request.user
            ).data
        )


    @extend_schema(request=ProfileUpdateSerializer, responses=UserSerializer)
    def patch(self, request):
        profile = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        profile.is_valid(raise_exception=True)
        if profile.validated_data:
            for field, value in profile.validated_data.items():
                setattr(request.user, field, value)
            request.user.save(update_fields=[*profile.validated_data, "updated_at"])
        return Response(UserSerializer(request.user).data)


class VerifyEmailView(APIView):
    throttle_scope = "verify_email"
    permission_classes = [
        permissions.AllowAny,
    ]

    @extend_schema(
        request=VerifyEmailSerializer,
        responses={
            200: VerifyEmailResponseSerializer,
        },
    )
    @transaction.atomic
    def post(
        self,
        request,
    ):
        serializer = VerifyEmailSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        try:
            user = consume_action_token(
                raw_token=(
                    serializer
                    .validated_data[
                        "token"
                    ]
                ),
                token_type=(
                    AccountActionToken
                    .TokenType
                    .VERIFY_EMAIL
                ),
            )

        except ValueError as exc:
            return Response(
                {
                    "detail": str(exc)
                },
                status=(
                    status
                    .HTTP_400_BAD_REQUEST
                ),
            )

        if not user.email_verified:
            user.email_verified = True

            user.save(
                update_fields=[
                    "email_verified",
                    "updated_at",
                ]
            )

            send_account_welcome(user, business=user.business_signup)

        SecurityEvent.objects.create(
            user=user,
            event_type=(
                SecurityEvent
                .EventType
                .EMAIL_VERIFIED
            ),
            ip_address=get_client_ip(
                request
            ),
            user_agent=get_user_agent(
                request
            ),
        )

        return Response(
            {
                "verified": True,
            }
        )


class PasswordChangeView(APIView):
    throttle_scope = "password_change"
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    @extend_schema(
        request=PasswordChangeSerializer,
        responses={
            200: (
                PasswordChangeResponseSerializer
            ),
        },
    )
    @transaction.atomic
    def post(
        self,
        request,
    ):
        serializer = (
            PasswordChangeSerializer(
                data=request.data,
                context={
                    "request": request,
                },
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        current_password = (
            serializer
            .validated_data[
                "current_password"
            ]
        )

        new_password = (
            serializer
            .validated_data[
                "new_password"
            ]
        )

        if not request.user.check_password(
            current_password
        ):
            return Response(
                {
                    "detail": (
                        "Current password "
                        "is incorrect."
                    )
                },
                status=(
                    status
                    .HTTP_400_BAD_REQUEST
                ),
            )

        if request.user.check_password(
            new_password
        ):
            return Response(
                {
                    "detail": (
                        "New password must be "
                        "different from the "
                        "current password."
                    )
                },
                status=(
                    status
                    .HTTP_400_BAD_REQUEST
                ),
            )

        request.user.set_password(
            new_password
        )

        request.user.save()

        revoke_all_user_refresh_tokens(
            user=request.user
        )

        SecurityEvent.objects.create(
            user=request.user,
            event_type=(
                SecurityEvent
                .EventType
                .PASSWORD_CHANGED
            ),
            ip_address=get_client_ip(
                request
            ),
            user_agent=get_user_agent(
                request
            ),
        )

        return Response(
            {
                "changed": True,
                "login_required": True,
            }
        )


class PasswordResetRequestView(APIView):
    throttle_scope = "password_reset"
    """
    Request a password-reset email.

    The response deliberately does not reveal whether
    an account exists for the submitted email.
    """

    permission_classes = [
        permissions.AllowAny,
    ]

    @extend_schema(
        request=(
            PasswordResetRequestSerializer
        ),
        responses={
            200: (
                PasswordResetRequestResponseSerializer
            ),
        },
    )
    @transaction.atomic
    def post(
        self,
        request,
    ):
        serializer = (
            PasswordResetRequestSerializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        email = (
            serializer
            .validated_data[
                "email"
            ]
        )

        user = (
            User.objects
            .filter(
                email=email,
                is_active=True,
            )
            .first()
        )

        if user is not None:
            SecurityEvent.objects.create(
                user=user,
                event_type=(
                    SecurityEvent
                    .EventType
                    .PASSWORD_RESET_REQUESTED
                ),
                ip_address=get_client_ip(
                    request
                ),
                user_agent=get_user_agent(
                    request
                ),
            )

            user_id = str(user.id)

            transaction.on_commit(
                lambda: (
                    send_password_reset_email
                    .delay(user_id)
                )
            )

        return Response(
            {
                "message": (
                    "If an account exists for "
                    "that email address, a "
                    "password reset link has "
                    "been sent."
                )
            }
        )


class PasswordResetConfirmView(APIView):
    throttle_scope = "password_reset_confirm"
    permission_classes = [
        permissions.AllowAny,
    ]

    @extend_schema(
        request=(
            PasswordResetConfirmSerializer
        ),
        responses={
            200: (
                PasswordResetConfirmResponseSerializer
            ),
        },
    )
    @transaction.atomic
    def post(
        self,
        request,
    ):
        serializer = (
            PasswordResetConfirmSerializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        try:
            user = consume_action_token(
                raw_token=(
                    serializer
                    .validated_data[
                        "token"
                    ]
                ),
                token_type=(
                    AccountActionToken
                    .TokenType
                    .PASSWORD_RESET
                ),
            )

        except ValueError as exc:
            return Response(
                {
                    "detail": str(exc)
                },
                status=(
                    status
                    .HTTP_400_BAD_REQUEST
                ),
            )

        user.set_password(
            serializer.validated_data[
                "new_password"
            ]
        )

        user.save()

        revoke_all_user_refresh_tokens(
            user=user
        )

        SecurityEvent.objects.create(
            user=user,
            event_type=(
                SecurityEvent
                .EventType
                .PASSWORD_RESET
            ),
            ip_address=get_client_ip(
                request
            ),
            user_agent=get_user_agent(
                request
            ),
        )

        return Response(
            {
                "reset": True,
                "login_required": True,
            }
        )