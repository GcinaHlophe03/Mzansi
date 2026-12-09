import jwt

from rest_framework import (
    authentication,
    exceptions,
)

from apps.accounts.models import User
from apps.accounts.services.jwt_service import (
    decode_access_token,
)


class MzansiJWTAuthentication(
    authentication.BaseAuthentication
):
    keyword = "Bearer"

    def authenticate(
        self,
        request,
    ):
        header = (
            authentication
            .get_authorization_header(
                request
            )
            .decode("utf-8")
        )

        if not header:
            return None

        parts = header.split()

        if len(parts) != 2:
            raise exceptions.AuthenticationFailed(
                "Invalid Authorization header."
            )

        if (
            parts[0].lower()
            != self.keyword.lower()
        ):
            return None

        token = parts[1]

        try:
            payload = decode_access_token(
                token
            )

            user = User.objects.get(
                pk=payload["sub"]
            )

        except (
            jwt.PyJWTError,
            User.DoesNotExist,
            KeyError,
            ValueError,
        ) as exc:
            raise exceptions.AuthenticationFailed(
                "Invalid or expired access token."
            ) from exc

        if user.clerk_subject:
            raise exceptions.AuthenticationFailed("Use Clerk sign-in for this account.")

        if not user.is_active:
            raise exceptions.AuthenticationFailed(
                "Account is inactive."
            )

        if (
            user.account_status
            != User.AccountStatus.ACTIVE
        ):
            raise exceptions.AuthenticationFailed(
                "Account is restricted."
            )

        return (
            user,
            payload,
        )

    def authenticate_header(
        self,
        request,
    ):
        return self.keyword