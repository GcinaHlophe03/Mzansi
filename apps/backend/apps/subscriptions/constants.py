class FeatureKeys:
    """
    Stable capability identifiers.

    These are NOT subscription plan names.

    Plans decide whether each capability is enabled.
    """

    PHYSICAL_PRODUCTS = "physical_products"

    SERVICES = "services"

    BOOKINGS = "bookings"

    RENTALS = "rentals"

    DIGITAL_PRODUCTS = "digital_products"

    ADVANCED_ANALYTICS = "advanced_analytics"

    BULK_IMPORT = "bulk_import"

    CUSTOM_PROMOTIONS = "custom_promotions"

    DIRECTORY_STOCK = "directory_stock"

    API_ACCESS = "api_access"

    PRIORITY_SUPPORT = "priority_support"

    FEATURED_LISTINGS = "featured_listings"

    CUSTOM_STOREFRONT = "custom_storefront"


class LimitKeys:
    """
    Stable usage-limit identifiers.
    """

    MAX_STORES = "max_stores"

    MAX_DIRECTORY_LISTINGS = "max_directory_listings"

    MAX_PRODUCTS = "max_products"

    MAX_SERVICES = "max_services"

    MAX_BOOKABLE_SERVICES = "max_bookable_services"

    MAX_RENTAL_LISTINGS = "max_rental_listings"

    MAX_DIGITAL_PRODUCTS = "max_digital_products"

    MAX_STAFF_MEMBERS = "max_staff_members"

    MAX_FEATURED_LISTINGS_PER_MONTH = (
        "max_featured_listings_per_month"
    )

    MAX_STORAGE_MB = "max_storage_mb"