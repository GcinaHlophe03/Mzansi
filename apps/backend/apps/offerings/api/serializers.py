from drf_spectacular.utils import (
    extend_schema_field,
)

from rest_framework import serializers

from apps.offerings.models import (
    Offering,
    OfferingMedia,
)


class PublicOfferingMediaSerializer(
    serializers.ModelSerializer
):
    """
    Public representation of media attached to
    a marketplace offering.

    The underlying object is stored in public
    object storage, so the API returns its public URL.
    """

    url = serializers.FileField(
        source="file",
        read_only=True,
    )

    class Meta:
        model = OfferingMedia

        fields = [
            "id",
            "media_type",
            "url",
            "alt_text",
            "sort_order",
            "is_primary",
        ]

        read_only_fields = fields


class PublicOfferingSerializer(
    serializers.ModelSerializer
):
    store_name = serializers.CharField(
        source="store.name",
        read_only=True,
    )

    store_slug = serializers.CharField(
        source="store.slug",
        read_only=True,
    )

    vendor_name = serializers.CharField(
        source=(
            "store.vendor.trading_name"
        ),
        read_only=True,
    )

    category_name = serializers.CharField(
        source="category.name",
        read_only=True,
    )

    category_slug = serializers.CharField(
        source="category.slug",
        read_only=True,
    )

    media = PublicOfferingMediaSerializer(
        many=True,
        read_only=True,
    )

    primary_media = (
        serializers.SerializerMethodField()
    )

    average_rating = (
        serializers.SerializerMethodField()
    )

    review_count = (
        serializers.SerializerMethodField()
    )

    def _rating_summary(
        self,
        obj,
    ):
        try:
            return obj.rating_summary
        except Exception:
            return None

    @extend_schema_field(
        PublicOfferingMediaSerializer
    )
    def get_primary_media(
        self,
        obj,
    ):
        media_items = list(
            obj.media.all()
        )

        primary = next(
            (
                media
                for media in media_items
                if media.is_primary
            ),
            None,
        )

        if primary is None:
            return None

        return (
            PublicOfferingMediaSerializer(
                primary,
                context=self.context,
            ).data
        )

    @extend_schema_field(
        serializers.DecimalField(
            max_digits=5,
            decimal_places=2,
        )
    )
    def get_average_rating(
        self,
        obj,
    ):
        summary = self._rating_summary(
            obj
        )

        if not summary:
            return "0.00"

        return summary.average_rating

    @extend_schema_field(
        serializers.IntegerField()
    )
    def get_review_count(
        self,
        obj,
    ):
        summary = self._rating_summary(
            obj
        )

        if not summary:
            return 0

        return summary.review_count

    class Meta:
        model = Offering

        fields = [
            "id",
            "title",
            "slug",
            "offering_type",
            "pricing_type",
            "short_description",
            "description",
            "base_price",
            "currency",
            "store_name",
            "store_slug",
            "vendor_name",
            "category_name",
            "category_slug",
            "media",
            "primary_media",
            "average_rating",
            "review_count",
            "published_at",
        ]

        read_only_fields = fields