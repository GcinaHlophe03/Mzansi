from django.contrib.auth import (
    password_validation,
)

from rest_framework import serializers

from apps.accounts.models import User


class UserSerializer(
    serializers.ModelSerializer
):
    class Meta:
        model = User

        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "phone_number",
            "email_verified",
            "phone_verified",
            "account_status",
            "date_joined",
            "is_staff",
        ]

        read_only_fields = [
            "id",
            "email",
            "email_verified",
            "phone_verified",
            "account_status",
            "date_joined",
            "is_staff",
        ]


class ProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["first_name", "last_name"]


class RegisterSerializer(
    serializers.Serializer
):
    terms_accepted = serializers.BooleanField(write_only=True)
    business_signup = serializers.BooleanField(required=False, default=False, write_only=True)

    def validate_terms_accepted(self, value):
        if not value:
            raise serializers.ValidationError("Accept the terms and conditions to create an account.")
        return value

    email = serializers.EmailField()

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    first_name = serializers.CharField(
        required=False,
        allow_blank=True,
    )

    last_name = serializers.CharField(
        required=False,
        allow_blank=True,
    )

    def validate_email(
        self,
        value,
    ):
        value = (
            value
            .strip()
            .lower()
        )

        if User.objects.filter(
            email=value
        ).exists():
            raise serializers.ValidationError(
                (
                    "An account with this "
                    "email already exists."
                )
            )

        return value

    def validate_password(
        self,
        value,
    ):
        password_validation.validate_password(
            value
        )

        return value


class LoginSerializer(
    serializers.Serializer
):
    email = serializers.EmailField()

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )


class RefreshSerializer(
    serializers.Serializer
):
    refresh = serializers.CharField()


class LogoutSerializer(
    serializers.Serializer
):
    refresh = serializers.CharField()


class VerifyEmailSerializer(
    serializers.Serializer
):
    token = serializers.CharField()


class PasswordChangeSerializer(
    serializers.Serializer
):
    current_password = (
        serializers.CharField(
            write_only=True,
            trim_whitespace=False,
        )
    )

    new_password = (
        serializers.CharField(
            write_only=True,
            trim_whitespace=False,
        )
    )

    def validate_new_password(
        self,
        value,
    ):
        request = self.context[
            "request"
        ]

        password_validation.validate_password(
            value,
            request.user,
        )

        return value


class PasswordResetRequestSerializer(
    serializers.Serializer
):
    email = serializers.EmailField()

    def validate_email(
        self,
        value,
    ):
        return (
            value
            .strip()
            .lower()
        )


class PasswordResetConfirmSerializer(
    serializers.Serializer
):
    token = serializers.CharField()

    new_password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    def validate_new_password(
        self,
        value,
    ):
        password_validation.validate_password(
            value
        )

        return value


class TokenPairSerializer(
    serializers.Serializer
):
    access = serializers.CharField(
        read_only=True,
    )

    refresh = serializers.CharField(
        read_only=True,
    )


class RegisterResponseSerializer(
    serializers.Serializer
):
    user = UserSerializer(
        read_only=True,
    )

    message = serializers.CharField(
        read_only=True,
    )


class LoginResponseSerializer(
    serializers.Serializer
):
    access = serializers.CharField(
        read_only=True,
    )

    refresh = serializers.CharField(
        read_only=True,
    )

    user = UserSerializer(
        read_only=True,
    )


class VerifyEmailResponseSerializer(
    serializers.Serializer
):
    verified = serializers.BooleanField(
        read_only=True,
    )


class PasswordChangeResponseSerializer(
    serializers.Serializer
):
    changed = serializers.BooleanField(
        read_only=True,
    )

    login_required = (
        serializers.BooleanField(
            read_only=True,
        )
    )


class PasswordResetRequestResponseSerializer(
    serializers.Serializer
):
    message = serializers.CharField(
        read_only=True,
    )


class PasswordResetConfirmResponseSerializer(
    serializers.Serializer
):
    reset = serializers.BooleanField(
        read_only=True,
    )

    login_required = (
        serializers.BooleanField(
            read_only=True,
        )
    )