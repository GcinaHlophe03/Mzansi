from apps.reviews.models import Review


def get_public_reviews(
    offering,
):
    return (
        Review.objects
        .filter(
            offering=offering,
            status=Review.Status.PUBLISHED,
        )
        .select_related(
            "reviewer",
        )
        .select_related(
            "seller_reply__author",
        )
        .order_by("-created_at")
    )