from django.conf import settings

from apps.notifications.services.notification_service import create_notification


def send_account_welcome(user, *, business):
    home = settings.WEB_URL.rstrip("/")
    if business:
        subject = "Welcome to Mzansi for businesses"
        body = (
            "Thanks for joining Mzansi, a directory that helps people discover and contact local businesses across South Africa.\n\n"
            "Open your Business dashboard, add your business details and photos, and submit your listing for review. "
            "We’ll email you when we’ve reviewed your application. Once published, customers can browse your catalogue and message you.\n\n"
            f"Set up your listing: {home}/dashboard/business/"
        )
    else:
        subject = "Welcome to Mzansi"
        body = (
            "Thanks for joining Mzansi. Browse South African businesses by category or city, "
            "save your favourites, explore catalogues, and message businesses directly.\n\n"
            f"Explore the directory: {home}/directory/"
        )
    create_notification(user=user, event_key="accounts.welcome", title=subject, body=body)
