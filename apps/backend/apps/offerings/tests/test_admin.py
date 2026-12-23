from io import BytesIO
from unittest.mock import patch
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.core.files.storage import storages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from apps.catalog.models import Category
from apps.offerings.models import Offering
from apps.stores.models import DirectoryListing
from apps.stores.services.store_service import create_store
from apps.vendors.services.vendor_service import create_vendor


class OfferingAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser(email="offering-admin@example.test", password="test-password")
        cls.vendor = create_vendor(owner=cls.admin, legal_name="Admin store vendor")
        cls.store = create_store(vendor=cls.vendor, created_by=cls.admin, name="Admin test store")
        cls.category = Category.objects.get(slug="technology")

    def setUp(self):
        self.client.force_login(self.admin)

    def photo(self, size=(32, 32)):
        buffer = BytesIO()
        Image.new("RGB", size, "green").save(buffer, format="PNG")
        return SimpleUploadedFile("photo.png", buffer.getvalue(), content_type="image/png")

    def offering_data(self, file):
        return {
            "store": self.store.pk,
            "category": self.category.pk,
            "offering_type": "SERVICE",
            "title": "Laptop check-up",
            "slug": "laptop-check-up",
            "pricing_type": "FIXED",
            "base_price": "125.00",
            "currency": "ZAR",
            "status": "DRAFT",
            "moderation_status": "NOT_REQUIRED",
            "created_by": self.admin.pk,
            "media-TOTAL_FORMS": "1",
            "media-INITIAL_FORMS": "0",
            "media-MIN_NUM_FORMS": "0",
            "media-MAX_NUM_FORMS": "1000",
            "media-0-media_type": "IMAGE",
            "media-0-file": file,
            "media-0-sort_order": "0",
        }

    def test_offering_with_photo_saves_and_serves_when_object_storage_is_down(self):
        with patch.object(storages["public"], "_save", side_effect=OSError("Object storage unavailable")):
            response = self.client.post(reverse("admin:offerings_offering_add"), self.offering_data(self.photo()))
        self.assertEqual(response.status_code, 302)
        media = Offering.objects.get(slug="laptop-check-up").media.get()
        url = urlsplit(media.file.url)
        image = self.client.get(f"{url.path}?{url.query}")
        self.assertEqual(image.status_code, 200)
        self.assertEqual(image["Content-Type"], "image/webp")

    def test_oversized_directory_photo_returns_form_error(self):
        response = self.client.post(reverse("admin:stores_directorylisting_add"), {
            "store": self.store.pk, "name": "Oversized listing", "listing_type": "PRODUCT",
            "price_type": "FIXED", "price": "50.00", "image": self.photo((5000, 5000)), "is_visible": "on",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context["adminform"].form, "image", "Choose an image smaller than 24 megapixels.")
        self.assertFalse(DirectoryListing.objects.filter(name="Oversized listing").exists())

    @override_settings(DIRECTORY_DATABASE_PHOTOS=False)
    def test_failed_external_upload_returns_admin_message_and_rolls_back(self):
        with patch.object(storages["public"], "_save", side_effect=OSError("Object storage unavailable")):
            response = self.client.post(
                reverse("admin:offerings_offering_add"), self.offering_data(self.photo()), follow=True,
            )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Media storage is unavailable. No changes were saved.")
        self.assertFalse(Offering.objects.filter(slug="laptop-check-up").exists())
