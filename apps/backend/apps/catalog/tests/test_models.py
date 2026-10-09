from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.catalog.models import Category


class CategoryModelTests(TestCase):

    def test_nested_category(self):
        parent = Category.objects.create(
            name="Electronics",
            slug="electronics",
        )

        child = Category.objects.create(
            parent=parent,
            name="Laptops",
            slug="laptops",
        )

        self.assertEqual(
            child.parent,
            parent,
        )

        self.assertIn(
            child,
            parent.children.all(),
        )

    def test_category_cannot_parent_itself(
        self,
    ):
        category = Category.objects.create(
            name="Electronics",
            slug="electronics",
        )

        category.parent = category

        with self.assertRaises(
            ValidationError
        ):
            category.full_clean()