import json
from functools import lru_cache
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

import jwt
from django.conf import settings
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework import authentication, exceptions

from apps.accounts.models import User


class ClerkUnavailable(exceptions.APIException):
    status_code = 503
    default_detail = "Account service is temporarily unavailable."


@lru_cache(maxsize=4)
def clerk_keys(issuer):
    return jwt.PyJWKClient(issuer + "/.well-known/jwks.json", timeout=5)


def verified_session(request, *, optional=False):
    issuer = settings.CLERK_ISSUER
    if not issuer:
        if optional:
            return None
        raise ClerkUnavailable()
    parts = authentication.get_authorization_header(request).split()
    if len(parts) != 2 or parts[0].lower() != b"bearer":
        if optional:
            return None
        raise exceptions.AuthenticationFailed("A Clerk session is required.")
    token = parts[1]
    try:
        unverified = jwt.decode(token, options={"verify_signature": False})
    except jwt.PyJWTError as exc:
        if optional:
            return None
        raise exceptions.AuthenticationFailed("Invalid Clerk session.") from exc
    if unverified.get("iss") != issuer and optional:
        return None
    if urlsplit(issuer).scheme != "https" or not settings.CLERK_ALLOWED_ORIGINS:
        raise ClerkUnavailable()
    try:
        key = clerk_keys(issuer).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token, key.key, algorithms=["RS256"], issuer=issuer,
            options={"require": ["iss", "sub", "exp", "iat", "nbf", "sid", "azp"], "verify_aud": False},
        )
    except jwt.PyJWKClientConnectionError as exc:
        raise ClerkUnavailable() from exc
    except jwt.PyJWTError as exc:
        raise exceptions.AuthenticationFailed("Invalid or expired Clerk session.") from exc
    if claims["azp"] not in settings.CLERK_ALLOWED_ORIGINS or not isinstance(claims["sub"], str):
        raise exceptions.AuthenticationFailed("This Clerk session cannot be used here.")
    if not claims["sub"].startswith("user_") or len(claims["sub"]) > 128:
        raise exceptions.AuthenticationFailed("Invalid Clerk account.")
    return claims


def require_active(user):
    if not user.is_active or user.is_staff or user.is_superuser or user.account_status != User.AccountStatus.ACTIVE:
        raise exceptions.PermissionDenied("This account cannot use Clerk sign-in.")


class ClerkAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        claims = verified_session(request, optional=True)
        if claims is None:
            return None
        try:
            user = User.objects.get(clerk_subject=claims["sub"])
        except User.DoesNotExist as exc:
            raise exceptions.AuthenticationFailed("Finish connecting your Mzansi account.") from exc
        require_active(user)
        return user, claims

    def authenticate_header(self, request):
        return "Bearer"


def get_clerk_profile(subject):
    if not settings.CLERK_SECRET_KEY:
        raise ClerkUnavailable()
    request = Request(
        "https://api.clerk.com/v1/users/" + quote(subject, safe=""),
        headers={"Accept": "application/json"},
    )
    request.add_unredirected_header("Authorization", "Bearer " + settings.CLERK_SECRET_KEY)
    try:
        with urlopen(request, timeout=5) as response:
            profile = json.load(response)
    except (OSError, ValueError) as exc:
        raise ClerkUnavailable() from exc
    for address in profile.get("email_addresses", []):
        if (
            address.get("id") == profile.get("primary_email_address_id")
            and (address.get("verification") or {}).get("status") == "verified"
        ):
            return profile, address["email_address"].strip().lower()
    raise exceptions.PermissionDenied("Confirm your primary email address before connecting Mzansi.")


class ClerkAuthenticationSchema(OpenApiAuthenticationExtension):
    target_class = ClerkAuthentication
    name = "clerkBearer"

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
