from drf_spectacular.extensions import (
    OpenApiAuthenticationExtension,
)


class MzansiJWTAuthenticationScheme(
    OpenApiAuthenticationExtension
):
    target_class = (
        "apps.accounts.authentication."
        "MzansiJWTAuthentication"
    )

    name = "bearerAuth"

    def get_security_definition(
        self,
        auto_schema,
    ):
        return {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
        }