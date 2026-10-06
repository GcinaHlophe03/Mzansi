from django.contrib.auth.forms import (
    UserChangeForm,
    UserCreationForm,
)

from .models import User


class CustomUserCreationForm(
    UserCreationForm
):
    class Meta(
        UserCreationForm.Meta
    ):
        model = User

        fields = (
            "email",
            "first_name",
            "last_name",
            "phone_number",
        )


class CustomUserChangeForm(
    UserChangeForm
):
    class Meta(
        UserChangeForm.Meta
    ):
        model = User

        fields = "__all__"