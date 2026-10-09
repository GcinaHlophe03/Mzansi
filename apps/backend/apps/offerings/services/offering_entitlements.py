from apps.offerings.models import Offering
from apps.subscriptions.constants import (
    FeatureKeys,
    LimitKeys,
)


OFFERING_ENTITLEMENTS = {
    Offering.OfferingType.PHYSICAL_PRODUCT: {
        "feature": (
            FeatureKeys.PHYSICAL_PRODUCTS
        ),
        "limit": (
            LimitKeys.MAX_PRODUCTS
        ),
    },

    Offering.OfferingType.SERVICE: {
        "feature": (
            FeatureKeys.SERVICES
        ),
        "limit": (
            LimitKeys.MAX_SERVICES
        ),
    },

    Offering.OfferingType.BOOKABLE_SERVICE: {
        "feature": (
            FeatureKeys.BOOKINGS
        ),
        "limit": (
            LimitKeys.MAX_BOOKABLE_SERVICES
        ),
    },

    Offering.OfferingType.RENTAL: {
        "feature": (
            FeatureKeys.RENTALS
        ),
        "limit": (
            LimitKeys.MAX_RENTAL_LISTINGS
        ),
    },

    Offering.OfferingType.DIGITAL_PRODUCT: {
        "feature": (
            FeatureKeys.DIGITAL_PRODUCTS
        ),
        "limit": (
            LimitKeys.MAX_DIGITAL_PRODUCTS
        ),
    },
}