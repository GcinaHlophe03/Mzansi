from django.urls import path

from .billing import OwnerBilling, payfast_billing_notify
from .activity import DirectoryActivity, StaffActivity
from .dashboard import (
    BusinessSummary, StaffApplication, StaffDecision, StaffPublish, StaffReviewList, StaffSummary,
)

from .hours import OwnedOperatingHours, PublicOperatingHours
from .reports import StaffStoreReportDecision, StaffStoreReports, SubmitStoreReport
from .views import (
    ContactEvent, ConversationList, FavoriteDetail, FavoriteList, MessageList,
    OwnedBusinessDetail, OwnedBusinessList, DirectorySubmission,
    OwnedListingDetail, OwnedListingList, PublicListingList,
)

urlpatterns = [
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
