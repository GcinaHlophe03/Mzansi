from django.urls import (
    include,
    path,
)

from rest_framework.routers import (
    DefaultRouter,
)

from apps.api.v1.seller.views import (
    SellerAnalyticsViewSet,
    SellerInventoryViewSet,
    SellerOfferingViewSet,
    SellerOrderViewSet,
    SellerStoreViewSet,
    SellerVendorViewSet,
)
from apps.carts.api.views import (
    CartViewSet,
)
from apps.catalog.api.views import (
    PublicCategoryViewSet,
)
from apps.checkout.api.views import (
    CheckoutViewSet,
)
from apps.notifications.api.views import (
    NotificationViewSet,
)
from apps.offerings.api.views import (
    PublicOfferingViewSet,
)
from apps.orders.api.views import (
    CustomerOrderViewSet,
)
from apps.search.api.views import (
    OfferingSearchView,
)
from apps.stores.api.views import (
    PublicStoreViewSet,
)


router = DefaultRouter()


# Public marketplace
router.register(
    "categories",
    PublicCategoryViewSet,
    basename="category",
)

router.register(
    "stores",
    PublicStoreViewSet,
    basename="store",
)

router.register(
    "offerings",
    PublicOfferingViewSet,
    basename="offering",
)


# Customer
router.register(
    "cart",
    CartViewSet,
    basename="cart",
)

router.register(
    "checkout",
    CheckoutViewSet,
    basename="checkout",
)

router.register(
    "orders",
    CustomerOrderViewSet,
    basename="order",
)

router.register(
    "notifications",
    NotificationViewSet,
    basename="notification",
)


# Seller
router.register(
    "seller/vendors",
    SellerVendorViewSet,
    basename="seller-vendor",
)

router.register(
    "seller/stores",
    SellerStoreViewSet,
    basename="seller-store",
)

router.register(
    "seller/offerings",
    SellerOfferingViewSet,
    basename="seller-offering",
)

router.register(
    "seller/inventory",
    SellerInventoryViewSet,
    basename="seller-inventory",
)

router.register(
    "seller/orders",
    SellerOrderViewSet,
    basename="seller-order",
)

router.register(
    "seller/analytics",
    SellerAnalyticsViewSet,
    basename="seller-analytics",
)


urlpatterns = [
    path(
        "auth/",
        include(
            "apps.accounts.api.urls"
        ),
    ),

    path(
        "search/",
        OfferingSearchView.as_view(),
        name="search",
    ),

    path(
        "",
        include(
            router.urls
        ),
    ),
]