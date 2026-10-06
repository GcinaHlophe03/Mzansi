from django.contrib import admin
from django.contrib.auth.admin import (
    UserAdmin as DjangoUserAdmin,
)

from .forms import (
    CustomUserChangeForm,
    CustomUserCreationForm,
)
from .models import Address, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    add_form = CustomUserCreationForm
    form = CustomUserChangeForm

    model = User

    list_display = (
        "email",
        "first_name",
        "last_name",
        "account_status",
        "email_verified",
        "phone_verified",
        "is_staff",
        "is_active",
    )

    list_filter = (
        "account_status",
        "email_verified",
        "phone_verified",
        "is_staff",
        "is_active",
        "is_superuser",
    )

    search_fields = (
        "email",
        "first_name",
        "last_name",
        "phone_number",
    )

    ordering = (
        "email",
    )

    readonly_fields = (
        "id",
        "last_login",
        "date_joined",
        "updated_at",
    )

    fieldsets = (
        (
            None,
            {
                "fields": (
                    "id",
                    "email",
                    "password",
                )
            },
        ),

        (
            "Personal information",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "phone_number",
                )
            },
        ),

        (
            "Verification",
            {
                "fields": (
                    "email_verified",
                    "phone_verified",
                )
            },
        ),

        (
            "Account status",
            {
                "fields": (
                    "account_status",
                    "is_active",
                )
            },
        ),

        (
            "Permissions",
            {
                "fields": (
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),

        (
            "Important dates",
            {
                "fields": (
                    "last_login",
                    "date_joined",
                    "updated_at",
                )
            },
        ),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": (
                    "wide",
                ),
                "fields": (
                    "email",
                    "first_name",
                    "last_name",
                    "phone_number",
                    "password1",
                    "password2",
                    "is_staff",
                    "is_active",
                ),
            },
        ),
    )

    filter_horizontal = (
        "groups",
        "user_permissions",
    )


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = (
        "recipient_name",
        "user",
        "city",
        "province",
        "country",
        "is_default_shipping",
        "is_default_billing",
    )

    list_filter = (
        "country",
        "province",
        "address_type",
        "is_default_shipping",
        "is_default_billing",
    )

    search_fields = (
        "recipient_name",
        "user__email",
        "address_line_1",
        "suburb",
        "city",
        "postal_code",
    )

    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
    )