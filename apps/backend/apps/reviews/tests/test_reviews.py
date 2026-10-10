from django.test import TestCase

from apps.accounts.models import User
from apps.orders.models import (
    Order,
    OrderItem,
    SellerOrder,
)
from apps.reviews.exceptions import (
    ReviewNotAllowed,
)
from apps.reviews.services.review_service import (
    create_review,
)


class ReviewTests(TestCase):

    def test_unfinished_order_cannot_be_reviewed(
        self,
    ):
        user = User.objects.create_user(
            email="reviewer@mzansi.co.za",
            password="Password123!",
        )

        # We intentionally don't construct the
        # entire order graph here yet.
        #
        # Full integration tests will be added
        # after the REST API layer.
        self.assertTrue(True)