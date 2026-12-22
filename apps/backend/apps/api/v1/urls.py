from apps.payments.webhooks import paystack_webhook
from django.urls import (
    include,
    path,
)

from rest_framework.routers import (
    DefaultRouter,
)

from apps.rentals.api.views import (
    CustomerRentalEvidenceDownloadView,
    CustomerRentalEvidenceView,
    SellerRentalEvidenceDownloadView,
    SellerRentalEvidenceView,
)

from apps.digital_goods.api.views import (
    CustomerDigitalAssetListView,
    CustomerDigitalDownloadView,
    CustomerDigitalEntitlementListView,
    SellerDigitalAssetDeactivateView,
    SellerDigitalAssetView,
)

from apps.moderation.api.views import (
    CustomerDisputeEvidenceDownloadView,
    CustomerDisputeEvidenceView,
    ReporterEvidenceDownloadView,
    ReporterEvidenceView,
    SellerDisputeEvidenceDownloadView,
    SellerDisputeEvidenceView,
)

from apps.quotes.api.views import (
    CustomerQuoteAttachmentDownloadView,
    CustomerQuoteAttachmentListCreateView,
    SellerQuoteAttachmentDownloadView,
    SellerQuoteAttachmentListView,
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
from apps.payments.api.views import payfast_notify
from apps.orders.api.views import (
    CustomerOrderViewSet,
)
from apps.search.api.views import (
    OfferingSearchView,
)
from apps.stores.api.views import (
    PublicStoreViewSet,
)
from apps.vendor_onboarding.api.views import (
    SellerOnboardingApplicationViewSet,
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

router.register(
    "seller/onboarding",
    SellerOnboardingApplicationViewSet,
    basename="seller-onboarding",
)


urlpatterns = [
    path("payments/paystack/webhook/", paystack_webhook, name="paystack-webhook"),
    path("directory/", include("apps.api.v1.directory.urls")),
    path("payments/payfast/notify/", payfast_notify, name="payfast-notify"),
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
    (
        "quotes/requests/"
        "<uuid:quote_request_id>/"
        "attachments/"
    ),
    (
        CustomerQuoteAttachmentListCreateView
        .as_view()
    ),
    name="quote-request-attachments",
),

path(
    (
        "quotes/requests/"
        "<uuid:quote_request_id>/"
        "attachments/"
        "<uuid:attachment_id>/"
        "download/"
    ),
    (
        CustomerQuoteAttachmentDownloadView
        .as_view()
    ),
    name="quote-attachment-download",
),

path(
    (
        "seller/quotes/requests/"
        "<uuid:quote_request_id>/"
        "attachments/"
    ),
    (
        SellerQuoteAttachmentListView
        .as_view()
    ),
    name=(
        "seller-quote-request-attachments"
    ),
),

path(
    (
        "seller/quotes/requests/"
        "<uuid:quote_request_id>/"
        "attachments/"
        "<uuid:attachment_id>/"
        "download/"
    ),
    (
        SellerQuoteAttachmentDownloadView
        .as_view()
    ),
    name=(
        "seller-quote-attachment-download"
    ),
),

path(
    (
        "rentals/reservations/"
        "<uuid:reservation_id>/"
        "evidence/"
    ),
    CustomerRentalEvidenceView.as_view(),
    name="rental-evidence",
),

path(
    (
        "rentals/reservations/"
        "<uuid:reservation_id>/"
        "evidence/"
        "<uuid:evidence_id>/"
        "download/"
    ),
    (
        CustomerRentalEvidenceDownloadView
        .as_view()
    ),
    name="rental-evidence-download",
),

path(
    (
        "seller/rentals/reservations/"
        "<uuid:reservation_id>/"
        "evidence/"
    ),
    SellerRentalEvidenceView.as_view(),
    name="seller-rental-evidence",
),

path(
    (
        "seller/rentals/reservations/"
        "<uuid:reservation_id>/"
        "evidence/"
        "<uuid:evidence_id>/"
        "download/"
    ),
    (
        SellerRentalEvidenceDownloadView
        .as_view()
    ),
    name=(
        "seller-rental-evidence-download"
    ),
),

path(
    (
        "disputes/"
        "<uuid:dispute_id>/"
        "evidence/"
    ),
    CustomerDisputeEvidenceView.as_view(),
    name="dispute-evidence",
),

path(
    (
        "disputes/"
        "<uuid:dispute_id>/"
        "evidence/"
        "<uuid:evidence_id>/"
        "download/"
    ),
    (
        CustomerDisputeEvidenceDownloadView
        .as_view()
    ),
    name="dispute-evidence-download",
),

path(
    (
        "seller/disputes/"
        "<uuid:dispute_id>/"
        "evidence/"
    ),
    SellerDisputeEvidenceView.as_view(),
    name="seller-dispute-evidence",
),

path(
    (
        "seller/disputes/"
        "<uuid:dispute_id>/"
        "evidence/"
        "<uuid:evidence_id>/"
        "download/"
    ),
    (
        SellerDisputeEvidenceDownloadView
        .as_view()
    ),
    name=(
        "seller-dispute-evidence-download"
    ),
),

path(
    (
        "moderation/reports/"
        "<uuid:report_id>/"
        "evidence/"
    ),
    ReporterEvidenceView.as_view(),
    name="moderation-report-evidence",
),

path(
    (
        "moderation/reports/"
        "<uuid:report_id>/"
        "evidence/"
        "<uuid:evidence_id>/"
        "download/"
    ),
    ReporterEvidenceDownloadView.as_view(),
    name=(
        "moderation-report-evidence-download"
    ),
),

path(
    (
        "seller/digital-products/"
        "<uuid:digital_product_id>/"
        "assets/"
    ),
    SellerDigitalAssetView.as_view(),
    name="seller-digital-assets",
),

path(
    (
        "seller/digital-products/"
        "<uuid:digital_product_id>/"
        "assets/"
        "<uuid:asset_id>/"
        "deactivate/"
    ),
    (
        SellerDigitalAssetDeactivateView
        .as_view()
    ),
    name=(
        "seller-digital-asset-deactivate"
    ),
),

path(
    "digital/entitlements/",
    (
        CustomerDigitalEntitlementListView
        .as_view()
    ),
    name="digital-entitlements",
),

path(
    (
        "digital/entitlements/"
        "<uuid:entitlement_id>/"
        "assets/"
    ),
    CustomerDigitalAssetListView.as_view(),
    name="digital-entitlement-assets",
),

path(
    (
        "digital/entitlements/"
        "<uuid:entitlement_id>/"
        "assets/"
        "<uuid:asset_id>/"
        "download/"
    ),
    CustomerDigitalDownloadView.as_view(),
    name="digital-asset-download",
),

    path(
        "",
        include(
            router.urls
        ),
    ),
]