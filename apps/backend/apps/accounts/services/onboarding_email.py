from django.conf import settings

from apps.notifications.services.notification_service import create_notification


def send_account_welcome(user, *, business):
    home = settings.WEB_URL.rstrip("/")
    if business:
        subject = "Welcome to Mzansi for businesses"
        body = (
            "Thanks for joining Mzansi, a directory that helps people discover and contact local businesses across South Africa.\n\n"
            "1. Create your listing. Add your business name, category, location and contact details. Upload a clear logo and a cover photo so customers can recognise you.\n\n"
            "2. Submit it for review. You can check progress in your Business dashboard. We’ll email you when a decision is available.\n\n"
            "3. Once you’re live, share your profile, build out your catalogue, and check your inbox for customer enquiries. Keep your hours and contact details up to date."
        )
    else:
        subject = "Welcome to Mzansi"
        body = (
            "Welcome to Mzansi, a directory for discovering and contacting local businesses across South Africa. Here are three ways to get started.\n\n"
            "1. Find businesses near you. Search by name or service, or browse by city and category to see what’s available nearby.\n\n"
            "2. Save what you like. Add a business to your favourites, or save products and services to your wishlist to revisit later.\n\n"
            "3. Get in touch. Open a business profile to browse its catalogue, check opening hours, and send a message. If you’ve used a business, you can share your experience in a review."
        )
    action_label = "Open your Business dashboard" if business else "Explore the directory"
    action_path = "/dashboard/business/" if business else "/directory/"
    create_notification(
        user=user, event_key="accounts.welcome", title=subject,
        body=f"{body}\n\n{action_label}: {home}{action_path}",
        data={"email_banner": "Set up your business listing" if business else "Discover local businesses",
              "email_action_label": action_label, "email_action_path": action_path},
    )
