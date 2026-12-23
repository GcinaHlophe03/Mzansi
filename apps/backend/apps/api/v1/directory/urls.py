from django.urls import path

from .billing import BusinessPlans, OwnerBilling, payfast_billing_notify
from .activity import DirectoryActivity, StaffActivity
from .dashboard import (
    BusinessSummary, StaffApplication, StaffDecision, StaffPublish, StaffReviewList, StaffSummary, StaffVerificationDownload,
)

from .eft import PendingTransfers, ReviewTransfer
from .finance import StaffSubscriptionLedger
from .featured import StaffFeaturedDetail, StaffFeaturedList
from .hours import OwnedOperatingHours, PublicOperatingHours
from .reports import StaffStoreReportDecision, StaffStoreReports, SubmitStoreReport
from .views import (
    ContactEvent, ConversationList, FavoriteDetail, FavoriteList, MessageList,
    OwnedBusinessDetail, OwnedBusinessList, DirectorySubmission,
    OwnedListingDetail, OwnedListingList, PublicListingList,
)

from .people import StaffPeople
from .promos import OwnerPromotionDetail, OwnerPromotions, PublicPromotions, StaffPromotionDetail, StaffPromotions
from .reviews import PublishedStoreReviews
from .sitemaps import location_sitemap, sitemap_index, sitemap_page
from .support import OwnerSupportThread, StaffSupportList, StaffSupportThread
from .team import OwnerTeam
from .wishlist import Wishlist, WishlistItem

urlpatterns = [
    path("dashboard/admin/eft/", PendingTransfers.as_view()),
    path("dashboard/admin/eft/<uuid:pk>/", ReviewTransfer.as_view()),
    path("dashboard/admin/finance/subscriptions/", StaffSubscriptionLedger.as_view(), name="directory-staff-subscription-ledger"),
    path("dashboard/admin/reviews/<uuid:pk>/documents/<uuid:document_id>/", StaffVerificationDownload.as_view(),
         name="directory-staff-verification-download"),
    path("business-plans/", BusinessPlans.as_view(), name="directory-business-plans"),
    path("my-businesses/<uuid:pk>/team/", OwnerTeam.as_view(), name="directory-owner-team"),

    path("dashboard/admin/featured/", StaffFeaturedList.as_view(), name="directory-staff-featured"),
    path("dashboard/admin/featured/<uuid:pk>/", StaffFeaturedDetail.as_view(), name="directory-staff-featured-set"),

    path("promotions/", PublicPromotions.as_view(), name="directory-home-promotions"),
    path("stores/<slug:slug>/promotions/", PublicPromotions.as_view(), name="directory-store-promotions"),
    path("my-businesses/<uuid:store_id>/promotions/", OwnerPromotions.as_view(), name="directory-owner-promotions"),
    path("my-businesses/<uuid:store_id>/promotions/<int:pk>/", OwnerPromotionDetail.as_view(), name="directory-owner-promotion"),
    path("dashboard/admin/promotions/", StaffPromotions.as_view(), name="directory-staff-promotions"),
    path("dashboard/admin/promotions/<int:pk>/", StaffPromotionDetail.as_view(), name="directory-staff-promotion"),

    path("my-businesses/<uuid:conversation_id>/support/", OwnerSupportThread.as_view(), name="directory-owner-support"),
    path("dashboard/admin/support/", StaffSupportList.as_view(), name="directory-staff-support"),
    path("dashboard/admin/support/<uuid:conversation_id>/", StaffSupportThread.as_view(), name="directory-staff-support-thread"),
    path("sitemap.xml", sitemap_index, name="directory-sitemap"),
    path("sitemap-locations-<int:page>.xml", location_sitemap, name="directory-location-sitemap"),
    path("sitemap-<int:page>.xml", sitemap_page, name="directory-sitemap-page"),
    path("dashboard/admin/users/", StaffPeople.as_view(), name="directory-staff-users"),
    path("stores/<slug:slug>/reviews/", PublishedStoreReviews.as_view(), name="directory-public-reviews"),
    path("wishlist/", Wishlist.as_view(), name="directory-wishlist"),
    path("wishlist/<uuid:pk>/", WishlistItem.as_view(), name="directory-wishlist-item"),
    path("my-businesses/<uuid:pk>/billing/", OwnerBilling.as_view(), name="directory-owner-billing"),
    path("billing/payfast/notify/", payfast_billing_notify, name="directory-payfast-billing-notify"),
    path("stores/<slug:slug>/report/", SubmitStoreReport.as_view(), name="directory-store-report"),
    path("dashboard/admin/reports/", StaffStoreReports.as_view(), name="directory-staff-reports"),
    path("dashboard/admin/reports/<uuid:pk>/decision/", StaffStoreReportDecision.as_view(), name="directory-report-decision"),
    path("stores/<slug:slug>/hours/", PublicOperatingHours.as_view(), name="directory-public-hours"),
    path("my-businesses/<uuid:pk>/hours/", OwnedOperatingHours.as_view(), name="directory-owned-hours"),
    path("dashboard/business/activity/", DirectoryActivity.as_view(), name="directory-business-activity"),
    path("dashboard/admin/activity/", StaffActivity.as_view(), name="directory-staff-activity"),
    path("dashboard/admin/reviews/<uuid:pk>/", StaffApplication.as_view(), name="directory-staff-application"),
    path("dashboard/admin/reviews/<uuid:pk>/decision/", StaffDecision.as_view(), name="directory-staff-decision"),
    path("stores/<slug:slug>/contact-event/", ContactEvent.as_view(), name="directory-contact-event"),
    path("dashboard/business/", BusinessSummary.as_view(), name="directory-business-summary"),
    path("dashboard/admin/", StaffSummary.as_view(), name="directory-staff-summary"),
    path("dashboard/admin/reviews/", StaffReviewList.as_view(), name="directory-staff-reviews"),
    path("dashboard/admin/reviews/<uuid:pk>/publish/", StaffPublish.as_view(), name="directory-staff-publish"),

    path("stores/<slug:slug>/listings/", PublicListingList.as_view(), name="directory-store-listings"),
    path("my-businesses/<uuid:pk>/submit/", DirectorySubmission.as_view(), name="directory-submit"),
    path("my-businesses/<uuid:store_id>/listings/", OwnedListingList.as_view(), name="directory-listings"),
    path("my-businesses/<uuid:store_id>/listings/<uuid:pk>/", OwnedListingDetail.as_view(), name="directory-listing"),

    path("my-businesses/", OwnedBusinessList.as_view(), name="directory-my-businesses"),
    path("my-businesses/<uuid:pk>/", OwnedBusinessDetail.as_view(), name="directory-my-business"),
    path("favorites/", FavoriteList.as_view(), name="directory-favorites"),
    path("favorites/<slug:slug>/", FavoriteDetail.as_view(), name="directory-favorite"),
    path("conversations/", ConversationList.as_view(), name="directory-conversations"),
    path("conversations/<uuid:conversation_id>/messages/", MessageList.as_view(), name="directory-messages"),
]
