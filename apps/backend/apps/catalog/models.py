import uuid

from django.core.exceptions import ValidationError
from django.db import models

from apps.common.files.storage import (
    public_storage,
)
from apps.common.files.validators import (
    validate_public_image,
)

class Category(models.Model):
    """
    Hierarchical marketplace category.

    Example:

        Electronics
        ├── Computers
        │   ├── Laptops
        │   └── Components
        └── Phones

    Categories apply to all Offering types, not only
    physical products.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
    )

    name = models.CharField(
        max_length=150,
    )

    slug = models.SlugField(
        max_length=180,
        unique=True,
    )

    description = models.TextField(
        blank=True,
    )

    image = models.ImageField(
    upload_to="categories/",
    storage=public_storage,
    validators=[
        validate_public_image,
    ],
    null=True,
    blank=True,
)
    is_active = models.BooleanField(
        default=True,
    )

    sort_order = models.PositiveIntegerField(
        default=0,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "catalog_category"

        verbose_name_plural = "Categories"

        ordering = [
            "sort_order",
            "name",
        ]

        indexes = [
            models.Index(
                fields=[
                    "parent",
                    "is_active",
                ],
                name="category_parent_active_idx",
            ),
        ]

    def __str__(self):
        return self.name

    def clean(self):
        """
        Prevent obvious category cycles such as:

            Electronics -> Electronics

        or:

            A -> B -> C -> A
        """

        super().clean()

        if not self.parent_id:
            return

        if self.pk and self.parent_id == self.pk:
            raise ValidationError(
                {
                    "parent": (
                        "A category cannot be its "
                        "own parent."
                    )
                }
            )

        current = self.parent

        visited = set()

        while current:
            if current.pk in visited:
                break

            visited.add(current.pk)

            if self.pk and current.pk == self.pk:
                raise ValidationError(
                    {
                        "parent": (
                            "This parent would create "
                            "a category cycle."
                        )
                    }
                )

            current = current.parent