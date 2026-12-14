from urllib.parse import urlsplit

from django.contrib.auth.models import Permission
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Category
from apps.moderation.models import ModerationAction, Report
from apps.stores.models import DirectoryPhoto, Store
from apps.stores.services.store_service import create_store
from apps.vendor_onboarding.models import VendorOnboardingApplication
from apps.vendors.models import Vendor, VendorMembership
from apps.vendors.services.vendor_service import create_vendor


class DirectoryTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(email="owner@example.com")
        self.customer = User.objects.create_user(email="customer@example.com")
        self.outsider = User.objects.create_user(email="outsider@example.com")
        vendor = create_vendor(owner=self.owner, legal_name="The Directory Shop")
        vendor.status = Vendor.Status.ACTIVE
        vendor.verification_status = Vendor.VerificationStatus.VERIFIED
        vendor.save()
        self.store = create_store(vendor=vendor, created_by=self.owner, name="The Directory Shop")
        self.store.status = Store.Status.ACTIVE
        self.store.save()
        self.client = APIClient()

    def test_directory_reviews_can_be_posted_without_checkout(self):
        path = f"/api/v1/directory/stores/{self.store.slug}/reviews/"
        data = {"rating": 5, "body": "Helpful service."}
        self.assertIn(self.client.post(path, data).status_code, [401, 403])

        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.post(path, data).status_code, 403)

        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.post(path, {**data, "rating": 6}).status_code, 400)
        result = self.client.post(path, {**data, "is_verified_transaction": True})
        self.assertEqual(result.status_code, 201, result.data)
        self.assertFalse(result.data["is_verified_transaction"])
        self.assertIsNone(result.data["item"])
        self.assertEqual(self.client.post(path, data).status_code, 400)

        self.client.force_authenticate(None)
        reviews = self.client.get(path).data["results"]
        self.assertEqual([review["body"] for review in reviews], [data["body"]])
        self.assertNotIn("reviewer", reviews[0])

    def test_opening_hours_and_whatsapp_are_owner_managed_and_public_only_for_published_stores(self):
        owner_profile = f"/api/v1/directory/my-businesses/{self.store.pk}/"
        owner_hours = owner_profile + "hours/"
        public_hours = f"/api/v1/directory/stores/{self.store.slug}/hours/"
        monday = {"weekday": 0, "is_closed": False, "opens_at": "18:00", "closes_at": "01:00"}
        sunday = {"weekday": 6, "is_closed": True, "opens_at": None, "closes_at": None}

        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.put(owner_hours, {"hours": [monday]}, format="json").status_code, 404)
        self.client.force_authenticate(self.owner)
        saved = self.client.put(owner_hours, {"hours": [sunday, monday]}, format="json")
        self.assertEqual(saved.status_code, 200, saved.data)
        self.assertEqual([day["weekday"] for day in saved.data["hours"]], [0, 6])
        duplicate = self.client.put(owner_hours, {"hours": [monday, monday]}, format="json")
        self.assertEqual(duplicate.status_code, 400)
        invalid_day = self.client.put(owner_hours, {"hours": [{**monday, "closes_at": None}]}, format="json")
        self.assertEqual(invalid_day.status_code, 400)
        self.assertEqual(self.client.get(owner_hours).data, saved.data)

        number = self.client.patch(owner_profile, {"whatsapp_number": "082 123 4567"})
        self.assertEqual(number.status_code, 200, number.data)
        self.assertEqual(number.data["whatsapp_number"], "+27821234567")
        self.assertEqual(self.client.patch(owner_profile, {"whatsapp_number": "not-a-number"}).status_code, 400)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(public_hours).data, saved.data)
        self.assertEqual(self.client.get(f"/api/v1/stores/{self.store.slug}/").data["whatsapp_number"], "+27821234567")
        self.assertEqual(self.client.post(f"/api/v1/directory/stores/{self.store.slug}/contact-event/",
                                          {"channel": "whatsapp"}).status_code, 204)

        self.store.status = Store.Status.DRAFT
        self.store.directory_review_state = Store.DirectoryReviewState.SUBMITTED
        self.store.save()
        self.assertEqual(self.client.get(public_hours).status_code, 404)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.put(owner_hours, {"hours": []}, format="json").status_code, 400)
        self.store.directory_review_state = Store.DirectoryReviewState.CHANGES
        self.store.save()
        self.assertEqual(self.client.put(owner_hours, {"hours": []}, format="json").data, {"hours": []})
        self.assertEqual(self.client.patch(owner_profile, {"whatsapp_number": ""}).data["whatsapp_number"], "")

    def test_store_report_is_private_deduplicated_and_moderated_by_permitted_staff(self):
        public = f"/api/v1/directory/stores/{self.store.slug}/report/"
        reports = "/api/v1/directory/dashboard/admin/reports/"
        payload = {"reason": "MISLEADING", "description": "The advertised terms do not match."}
        self.assertEqual(self.client.post(public, payload).status_code, 401)
        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.post(public, {"reason": "OTHER"}).status_code, 400)
        for _ in range(2):
            self.assertEqual(self.client.post(public, payload).status_code, 204)
        report = Report.objects.get(target_id=self.store.pk)
        self.assertEqual(report.target_snapshot["name"], self.store.name)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.get(reports).status_code, 403)

        staff = User.objects.create_user(email="moderator@example.com", is_staff=True)
        permission_names = ["view_report", "change_report", "add_moderationcase",
                            "change_moderationcase", "add_moderationaction"]
        staff.user_permissions.add(*Permission.objects.filter(
            content_type__app_label="moderation", codename__in=permission_names,
        ))
        self.client.force_authenticate(staff)
        result = self.client.get(reports + "?status=OPEN").data["results"][0]
        self.assertEqual(result["description"], payload["description"])
        self.assertNotIn("reporter", result)
        decision = reports + f"{report.pk}/decision/"
        self.assertEqual(self.client.post(decision, {"action": "INVESTIGATE"}).status_code, 200)
        self.assertEqual(self.client.get(reports + "?status=UNDER_REVIEW").data["count"], 1)
        hide = {"action": "HIDE", "note": "Confirmed misleading listing."}
        self.assertEqual(self.client.post(decision, hide).status_code, 403)
        staff.user_permissions.add(Permission.objects.get(content_type__app_label="stores", codename="change_store"))
        self.client.force_authenticate(User.objects.get(pk=staff.pk))
        self.assertEqual(self.client.post(decision, {"action": "HIDE"}).status_code, 400)
        result = self.client.post(decision, hide)
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(result.data["decision_note"], hide["note"])
        self.assertEqual(result.data["status"], Report.Status.RESOLVED)
        action = ModerationAction.objects.get(case__report=report)
        self.assertEqual(action.actor, staff)
        self.assertEqual(action.action_type, ModerationAction.ActionType.HIDE_STORE)
        self.assertEqual(self.client.post(decision, hide).status_code, 400)
        self.assertEqual(self.client.get(f"/api/v1/stores/{self.store.slug}/").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/stores/").data["count"], 0)

    def test_alphabetical_directory_combines_public_filters(self):
        self.store.name = "zebra Studio"
        self.store.city = "Durban"
        self.store.province = "KwaZulu-Natal"
        self.store.save()
        other_vendor = create_vendor(owner=self.outsider, legal_name="Apple Studio")
        other_vendor.status = Vendor.Status.ACTIVE
        other_vendor.verification_status = Vendor.VerificationStatus.VERIFIED
        other_vendor.save()
        other = create_store(vendor=other_vendor, name="Apple Studio", created_by=self.outsider)
        other.status = Store.Status.ACTIVE
        other.city = "Durban"
        other.province = "KwaZulu-Natal"
        other.save()
        filters = {"ordering": "name", "search": "studio", "city": "Durban"}
        businesses = self.client.get("/api/v1/stores/", filters).data["results"]
        self.assertEqual([store["name"] for store in businesses], ["Apple Studio", "zebra Studio"])
        result = self.client.get("/api/v1/stores/", {**filters, "letter": "z"}).data["results"]
        self.assertEqual([store["name"] for store in result], ["zebra Studio"])
        other.status = Store.Status.DRAFT
        other.save()
        result = self.client.get("/api/v1/stores/", filters).data["results"]
        self.assertEqual([store["name"] for store in result], ["zebra Studio"])

    def test_store_search_and_user_scoped_favorites(self):
        results = self.client.get("/api/v1/stores/", {"search": "Directory"}).data["results"]
        self.assertEqual([item["slug"] for item in results], [self.store.slug])
        favorite = f"/api/v1/directory/favorites/{self.store.slug}/"
        favorites = "/api/v1/directory/favorites/"
        self.assertEqual(self.client.put(favorite).status_code, 401)
        self.client.force_authenticate(self.customer)
        for _ in range(2):
            self.assertEqual(self.client.put(favorite).status_code, 204)
        self.assertEqual(self.client.get(favorites).data["count"], 1)
        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.delete(favorite).status_code, 204)
        self.assertEqual(self.client.get(favorites).data["count"], 0)
        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.get(favorites).data["count"], 1)
        self.assertEqual(self.client.delete(favorite).status_code, 204)
        self.assertEqual(self.client.get(favorites).data["count"], 0)

    def test_directory_message_emails_verified_recipients_once_per_thread_burst(self):
        from django.core import mail
        from apps.notifications.models import NotificationPreference

        self.owner.email_verified = True
        self.owner.save(update_fields=["email_verified"])
        self.customer.email_verified = True
        self.customer.save(update_fields=["email_verified"])
        NotificationPreference.objects.create(
            user=self.owner, event_key="directory.new_message", push_enabled=False,
        )
        self.client.force_authenticate(self.customer)
        started = self.client.post("/api/v1/directory/conversations/", {"store_slug": self.store.slug})
        path = f"/api/v1/directory/conversations/{started.data['id']}/messages/"
        with self.captureOnCommitCallbacks(execute=True):
            for _ in range(2):
                self.assertEqual(self.client.post(path, {"body": "Private message contents."}).status_code, 201)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.owner.email])
        self.assertNotIn("Private message contents.", mail.outbox[0].body)
        self.assertIn(started.data["id"], mail.outbox[0].body)
        self.client.force_authenticate(self.owner)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.post(path, {"body": "Private reply."}).status_code, 201)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[1].to, [self.customer.email])

    def test_customer_and_vendor_can_reply_and_outsiders_cannot(self):
        self.customer.first_name = "Lindiwe"
        self.customer.save(update_fields=["first_name"])
        self.client.force_authenticate(self.customer)
        conversations = "/api/v1/directory/conversations/"
        payload = {"store_slug": self.store.slug}
        first = self.client.post(conversations, payload)
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(first.data["participant_name"], "")
        replay = self.client.post(conversations, payload)
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(first.data["id"], replay.data["id"])
        messages = conversations + first.data["id"] + "/messages/"
        self.assertEqual(self.client.post(messages, {"body": "Hello!"}).status_code, 201)
        self.client.force_authenticate(self.owner)
        inbox = self.client.get(conversations).data
        self.assertEqual(inbox["count"], 1)
        self.assertEqual(inbox["results"][0]["participant_name"], "Lindiwe")
        self.assertFalse(self.client.get(messages).data["results"][0]["is_mine"])
        self.assertEqual(self.client.post(messages, {"body": "How can I help?"}).status_code, 201)
        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.get(conversations).data["count"], 0)
        self.assertEqual(self.client.get(messages).status_code, 404)
        self.assertEqual(self.client.post(messages, {"body": "Hello"}).status_code, 404)
        VendorMembership.objects.filter(user=self.owner).update(status=VendorMembership.Status.SUSPENDED)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.get(messages).status_code, 404)
        self.client.force_authenticate(self.customer)
        history = self.client.get(messages).data["results"]
        self.assertEqual([item["body"] for item in history], ["How can I help?", "Hello!"])

    def test_chat_image_is_reencoded_and_download_requires_thread_membership(self):
        from io import BytesIO

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        self.client.force_authenticate(self.customer)
        started = self.client.post("/api/v1/directory/conversations/", {"store_slug": self.store.slug})
        path = f"/api/v1/directory/conversations/{started.data['id']}/messages/"

        bad = self.client.post(path, {
            "attachment": SimpleUploadedFile("fake.png", b"not an image", content_type="image/png"),
        }, format="multipart")
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(self.client.get(path).data["count"], 0)

        image = BytesIO()
        Image.new("RGB", (32, 32), "red").save(image, format="PNG")
        sent = self.client.post(path, {
            "attachment": SimpleUploadedFile("private-name.png", image.getvalue(), content_type="image/png"),
        }, format="multipart")
        self.assertEqual(sent.status_code, 201, sent.data)
        self.assertEqual(sent.data["body"], "")
        attachment = sent.data["attachments"][0]
        self.assertEqual(attachment["original_filename"], "Chat image.webp")
        self.assertNotIn("file", attachment)

        self.client.force_authenticate(self.owner)
        download = self.client.get(path, {"attachment": attachment["id"]})
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download["Content-Type"], "image/webp")
        self.assertEqual(download["Cache-Control"], "private, no-store")
        self.assertIn("attachment;", download["Content-Disposition"])
        with Image.open(BytesIO(b"".join(download.streaming_content))) as decoded:
            self.assertEqual(decoded.format, "WEBP")

        self.client.force_authenticate(self.outsider)
        another = self.client.post("/api/v1/directory/conversations/", {"store_slug": self.store.slug})
        other_path = f"/api/v1/directory/conversations/{another.data['id']}/messages/"
        self.assertEqual(self.client.get(other_path, {"attachment": attachment["id"]}).status_code, 404)
        upload = {"attachment": SimpleUploadedFile("invalid.png", b"invalid")}
        self.assertEqual(self.client.post(path, upload, format="multipart").status_code, 404)
        self.assertEqual(self.client.get(path, {"attachment": attachment["id"]}).status_code, 404)
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(path, {"attachment": attachment["id"]}).status_code, [401, 403])

    def test_business_registration_category_search_and_owner_upload(self):
        from io import BytesIO

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        self.client.force_authenticate(self.customer)
        payload = {"name": "Directory Accounting", "category": "professional-services",
                   "description": "Bookkeeping for local businesses.", "short_description": "Local bookkeeping",
                   "city": "Durban", "province": "KwaZulu-Natal", "website_url": "https://example.com/",
                   "legal_name": "Directory Accounting Pty Ltd", "business_type": "PRIVATE_COMPANY",
                   "registration_number": "DIR-000001"}
        created = self.client.post("/api/v1/directory/my-businesses/", payload)
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data["status"], "DRAFT")
        slug = created.data["slug"]
        business = Store.objects.get(slug=slug)
        self.assertEqual(business.city, "Durban")
        self.assertEqual(business.vendor.legal_name, "Directory Accounting Pty Ltd")
        application = VendorOnboardingApplication.objects.get(vendor=business.vendor)
        self.assertEqual(application.status, VendorOnboardingApplication.Status.DRAFT)
        self.assertEqual(application.industry, "Professional Services")
        self.assertEqual(self.client.get(f"/api/v1/stores/{slug}/").status_code, 404)

        file = BytesIO()
        Image.new("RGB", (32, 32), "green").save(file, format="PNG")
        image = SimpleUploadedFile("logo.png", file.getvalue(), content_type="image/png")
        upload = self.client.post(f"/api/v1/seller/stores/{business.pk}/logo/", {"file": image}, format="multipart")
        self.assertEqual(upload.status_code, 200, upload.data)
        photo_url = urlsplit(upload.data["logo"])
        self.assertTrue(photo_url.path.startswith("/directory-photos/"))
        self.assertEqual(DirectoryPhoto.objects.count(), 1)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(photo_url.path).status_code, 404)
        served = self.client.get(f"{photo_url.path}?{photo_url.query}")
        self.assertEqual(served.status_code, 200)
        self.assertEqual(served["Content-Type"], "image/webp")
        self.assertEqual(Image.open(BytesIO(served.content)).size, (32, 32))

        self.client.force_authenticate(self.outsider)
        edit = self.client.patch(f"/api/v1/directory/my-businesses/{business.pk}/", {"name": "Changed"})
        self.assertEqual(edit.status_code, 404)

        business.vendor.status = Vendor.Status.ACTIVE
        business.vendor.verification_status = Vendor.VerificationStatus.VERIFIED
        business.vendor.save()
        business.status = Store.Status.ACTIVE
        business.save()
        results = self.client.get("/api/v1/stores/", {"category": "professional-services"}).data["results"]
        self.assertEqual([item["slug"] for item in results], [slug])
        self.assertEqual(results[0]["city"], "Durban")
        self.assertNotIn("registration_number", results[0])
        self.client.force_authenticate(self.customer)
        edit = self.client.patch(f"/api/v1/directory/my-businesses/{business.pk}/", {"registration_number": "CHANGED"})
        self.assertEqual(edit.status_code, 400, edit.data)

    def test_listings_and_clean_paths(self):
        self.store.city = "Cape Town"
        self.store.province = "Western Cape"
        self.store.category = Category.objects.get(slug="professional-services-accounting-tax")
        self.store.save()
        profile = self.client.get(f"/api/v1/stores/{self.store.slug}/")
        self.assertEqual(profile.data["directory_path"],
                         f"/western-cape/cape-town/professional-services/accounting-tax/{self.store.slug}/")
        private = f"/api/v1/directory/my-businesses/{self.store.pk}/listings/"
        public = f"/api/v1/directory/stores/{self.store.slug}/listings/"
        self.client.force_authenticate(self.outsider)
        payload = {"name": "Tax consultation", "listing_type": "SERVICE", "price_type": "FIXED"}
        self.assertEqual(self.client.post(private, payload, format="json").status_code, 404)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.post(private, payload, format="json").status_code, 400)
        result = self.client.post(private, {**payload, "price": "250.00"}, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(public).data["results"][0]["price"], "250.00")
        self.client.force_authenticate(self.owner)
        result = self.client.patch(private + str(result.data["id"]) + "/", {"is_visible": False}, format="json")
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(self.client.get(public).data["count"], 0)

    def test_business_support_is_private_and_staff_can_reply(self):
        owner_path = f"/api/v1/directory/my-businesses/{self.store.pk}/support/"
        staff_path = "/api/v1/directory/dashboard/admin/support/"
        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.get(owner_path).status_code, 404)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.get(owner_path).data["count"], 0)
        self.assertEqual(self.client.post(owner_path, {"body": "Could you help with my listing?"}).status_code, 201)
        self.assertEqual(self.client.get(staff_path).status_code, 403)
        staff = User.objects.create_superuser(email="support-staff@example.test", password="Support-test-123!")
        self.client.force_authenticate(staff)
        thread = self.client.get(staff_path).data["results"][0]
        self.assertEqual(thread["owner"], self.owner.email)
        self.assertEqual(self.client.post(staff_path + thread["id"] + "/", {"body": "Yes, what do you need?"}).status_code, 201)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.get(owner_path).data["results"][0]["body"], "Yes, what do you need?")

    def test_premium_placement_promotions_team_and_stock_are_scoped(self):
        from apps.subscriptions.models import SubscriptionPlan, VendorSubscription
        from apps.subscriptions.services.subscription_service import change_subscription

        premium = SubscriptionPlan.objects.get(code="DIRECTORY_PREMIUM")
        self.assertEqual(str(premium.monthly_price), "299.00")
        premium.is_active = True
        premium.save(update_fields=["is_active"])
        change_subscription(vendor=self.store.vendor, new_plan=premium,
                            billing_interval=VendorSubscription.BillingInterval.MONTHLY)
        owner_base = f"/api/v1/directory/my-businesses/{self.store.pk}/"
        promotions = "/api/v1/directory/promotions/"
        staff_promos = "/api/v1/directory/dashboard/admin/promotions/"
        placement = "/api/v1/directory/dashboard/admin/featured/"
        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.get(owner_base + "team/").status_code, 404)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.get(owner_base + "team/").data["results"][0]["email"], self.owner.email)
        promo = self.client.post(owner_base + "promotions/", {"title": "Summer sale", "homepage_rank": 1}, format="json")
        self.assertEqual(promo.status_code, 201, promo.data)
        self.assertEqual(self.client.get(promotions).data["count"], 1)
        self.assertTrue(self.client.get("/api/v1/stores/").data["results"][0]["has_promotions"])
        self.assertEqual(self.client.get(f"/api/v1/directory/stores/{self.store.slug}/promotions/").data["count"], 1)
        product = self.client.post(owner_base + "listings/", {
            "name": "Test product", "listing_type": "PRODUCT", "price_type": "QUOTE", "stock_quantity": 8,
        }, format="json")
        self.assertEqual(product.status_code, 201, product.data)
        self.assertEqual(product.data["stock_quantity"], 8)
        listing = self.client.get(f"/api/v1/directory/stores/{self.store.slug}/listings/").data["results"][0]
        self.assertNotIn("stock_quantity", listing)

        self.client.force_authenticate(User.objects.create_superuser(email="promo-staff@example.test", password="Promo-test-123!"))
        self.assertEqual(self.client.patch(placement + str(self.store.pk) + "/", {"feature_priority": 2}).status_code, 200)
        staff_promo = self.client.post(staff_promos, {
            "business": self.store.slug, "title": "Staff pick", "is_visible": True,
        }, format="json")
        self.assertEqual(staff_promo.status_code, 201, staff_promo.data)
        self.assertEqual(self.client.get(promotions).data["count"], 2)
        self.assertEqual(self.client.patch(
            staff_promos + str(staff_promo.data["id"]) + "/", {"homepage_rank": 0}, format="json",
        ).status_code, 200)
        self.client.force_authenticate(None)
        self.assertEqual([row["title"] for row in self.client.get(promotions).data["results"]],
                         ["Staff pick", "Summer sale"])
        self.assertEqual(self.client.get("/api/v1/stores/", {"featured": 1}).data["count"], 0)
        self.assertEqual(self.client.get("/api/v1/stores/", {"premium": 1}).data["count"], 1)

    def test_site_map_lists_public_profiles_only(self):
        self.store.city = "Durban"
        self.store.province = "KwaZulu-Natal"
        self.store.category = Category.objects.get(slug="food-dining-cafes")
        self.store.save(update_fields=["city", "province", "category"])
        index = "/api/v1/directory/sitemap.xml"
        locations = "/api/v1/directory/sitemap-locations-1.xml"
        self.assertContains(self.client.get(index), "/sitemap-1.xml")
        self.assertContains(self.client.get(index), "/sitemap-locations-1.xml")
        self.assertContains(
            self.client.get(locations), "/directory/food-dining-cafes/?city=Durban&amp;province=KwaZulu-Natal",
        )
        sitemap = "/api/v1/directory/sitemap-1.xml"
        self.assertContains(self.client.get(sitemap), self.store.slug)
        self.store.status = Store.Status.DRAFT
        self.store.save(update_fields=["status"])
        self.assertNotContains(self.client.get(sitemap), self.store.slug)
        self.assertNotContains(self.client.get(index), "/sitemap-locations-1.xml")
        self.assertEqual(self.client.get(locations).status_code, 404)

    def test_directory_package_counts_products_and_services_together(self):
        from apps.subscriptions.models import SubscriptionPlan, VendorSubscription
        from apps.subscriptions.services.subscription_service import change_subscription

        basic = SubscriptionPlan.objects.get(code="DIRECTORY_BASIC")
        self.assertEqual(str(basic.monthly_price), "99.00")
        basic.is_active = True
        basic.save(update_fields=["is_active"])
        change_subscription(vendor=self.store.vendor, new_plan=basic,
                            billing_interval=VendorSubscription.BillingInterval.MONTHLY)
        self.client.force_authenticate(self.owner)
        path = f"/api/v1/directory/my-businesses/{self.store.pk}/listings/"
        for index in range(6):
            result = self.client.post(path, {
                "name": f"Catalogue item {index}", "listing_type": "PRODUCT" if index % 2 else "SERVICE",
                "price_type": "QUOTE",
            }, format="json")
            self.assertEqual(result.status_code, 201 if index < 5 else 400, result.data)

    def test_wishlist_visibility_and_staff_user_counts(self):
        from apps.stores.models import DirectoryListing

        listing = DirectoryListing.objects.create(
            store=self.store, name="Tax consultation", listing_type="SERVICE", price_type="QUOTE",
        )
        wishlist = "/api/v1/directory/wishlist/"
        saved = wishlist + f"{listing.pk}/"
        people = "/api/v1/directory/dashboard/admin/users/"
        self.assertEqual(self.client.put(saved).status_code, 401)
        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.get(people).status_code, 403)
        self.assertEqual(self.client.put(saved).status_code, 204)
        self.assertEqual(self.client.put(saved).status_code, 204)
        result = self.client.get(wishlist)
        self.assertEqual(result.data["count"], 1)
        self.assertEqual(result.data["results"][0]["store"]["slug"], self.store.slug)
        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.get(wishlist).data["count"], 0)
        self.assertEqual(self.client.delete(saved).status_code, 204)

        staff = User.objects.create_superuser(email="people-admin@example.com", password="People-test-123!")
        self.client.force_authenticate(staff)
        users = self.client.get(people, {"search": self.owner.email})
        self.assertEqual(users.status_code, 200, users.data)
        self.assertEqual(users.data["count"], 1)
        owner = users.data["results"][0]
        self.assertEqual([owner["businesses"], owner["listings"]], [1, 1])
        self.assertNotIn("clerk_subject", owner)

        self.client.force_authenticate(self.customer)
        listing.is_visible = False
        listing.save()
        self.assertEqual(self.client.get(wishlist).data["count"], 0)
        self.assertEqual(self.client.put(saved).status_code, 404)
        self.assertEqual(self.client.delete(saved).status_code, 204)

    def test_dashboards_are_scoped_and_staff_cannot_publish_unverified_store(self):
        from django.utils import timezone

        staff = User.objects.create_superuser(email="directory-staff@example.test", password="Staff-test-123!")
        self.store.status = Store.Status.DRAFT
        self.store.directory_submitted_at = timezone.now()
        self.store.save()
        self.store.vendor.verification_status = Vendor.VerificationStatus.PENDING
        self.store.vendor.save()
        base = "/api/v1/directory/dashboard/"
        publish = f"{base}admin/reviews/{self.store.pk}/publish/"

        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.get(base + "business/").data["stores"], 0)
        self.assertEqual(self.client.get(base + "admin/").status_code, 403)
        self.assertEqual(self.client.post(publish).status_code, 403)

        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.get(base + "business/").data["submitted"], 1)

        self.client.force_authenticate(staff)
        self.assertEqual(self.client.get(base + "admin/reviews/").data["count"], 1)
        self.assertEqual(self.client.post(publish).status_code, 400)
        self.store.vendor.verification_status = Vendor.VerificationStatus.VERIFIED
        self.store.vendor.save()
        published = self.client.post(publish)
        self.assertEqual(published.status_code, 200, published.data)
        self.assertEqual(self.client.get(base + "admin/reviews/").data["count"], 0)
        history = self.client.get(base + "admin/reviews/", {"state": "ALL"}).data
        self.assertEqual(history["count"], 1)
        self.assertEqual(history["results"][0]["directory_review_state"], "APPROVED")
        self.assertEqual(self.client.get(f"/api/v1/stores/{self.store.slug}/").status_code, 200)

    def test_submitted_application_stays_in_queue_when_publication_status_differs(self):
        staff = User.objects.create_superuser(email="queue-reviewer@example.test", password="Reviewer-test-123!")
        self.store.directory_review_state = Store.DirectoryReviewState.SUBMITTED
        self.store.directory_submitted_at = None
        self.store.save(update_fields=["directory_review_state", "directory_submitted_at"])
        self.assertEqual(self.store.status, Store.Status.ACTIVE)
        self.assertEqual(self.client.get(f"/api/v1/stores/{self.store.slug}/").status_code, 404)

        queue = "/api/v1/directory/dashboard/admin/reviews/"
        application = f"{queue}{self.store.pk}/"
        self.client.force_authenticate(staff)
        for path in (queue, queue + "?state=ALL"):
            response = self.client.get(path)
            self.assertEqual([row["id"] for row in response.data["results"]], [str(self.store.pk)])
            self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertTrue(self.client.get(application).data["can_decide"])

        self.store.status = Store.Status.PAUSED
        self.store.save(update_fields=["status"])
        self.assertEqual(self.client.get(queue).data["count"], 1)
        self.assertFalse(self.client.get(application).data["can_decide"])
        self.assertEqual(self.client.post(application + "decision/", {"decision": "APPROVED"}).status_code, 400)

        self.store.status = Store.Status.ACTIVE
        self.store.save(update_fields=["status"])
        decision = self.client.post(application + "decision/", {"decision": "APPROVED"})
        self.assertEqual(decision.status_code, 200, decision.data)
        self.store.refresh_from_db()
        self.assertIsNotNone(self.store.directory_submitted_at)
        self.assertEqual(self.client.get(queue).data["count"], 0)
        self.assertEqual(self.client.get(queue + "?state=ALL").data["count"], 1)

    def test_staff_can_review_and_publish_directory_only_without_verifying_vendor(self):
        from django.core import mail

        self.owner.email_verified = True
        self.owner.save(update_fields=["email_verified"])
        staff = User.objects.create_superuser(email="reviewer@example.test", password="Reviewer-test-123!")
        self.store.status = Store.Status.DRAFT
        self.store.directory_type = Store.DirectoryType.SERVICES
        self.store.category = Category.objects.get(slug="professional-services")
        self.store.city = "Durban"
        self.store.province = "KwaZulu-Natal"
        self.store.description = "Accounting services"
        self.store.support_email = "directory@example.test"
        self.store.save()
        self.store.vendor.status = Vendor.Status.DRAFT
        self.store.vendor.verification_status = Vendor.VerificationStatus.NOT_SUBMITTED
        self.store.vendor.save()
        submit = f"/api/v1/directory/my-businesses/{self.store.pk}/submit/"
        application = f"/api/v1/directory/dashboard/admin/reviews/{self.store.pk}/"
        decision = application + "decision/"

        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.post(submit, {}).status_code, 400)
        self.assertEqual(self.client.post(submit, {"authorized_representative": True}, format="json").status_code, 200)
        self.assertEqual(self.client.get(application).status_code, 403)
        self.client.force_authenticate(staff)
        details = self.client.get(application)
        self.assertEqual(details.data["support_email"], "directory@example.test")
        self.store.refresh_from_db()
        self.assertIsNotNone(self.store.directory_authorized_at)
        self.assertEqual(self.client.post(decision, {"decision": "CHANGES"}, format="json").status_code, 400)
        changes = self.client.post(decision, {"decision": "CHANGES", "note": "Add opening details."}, format="json")
        self.assertEqual(changes.status_code, 200, changes.data)
        self.assertEqual(changes.data["reviews"][0]["note"], "Add opening details.")

        self.client.force_authenticate(self.owner)
        stored = self.client.get(f"/api/v1/directory/my-businesses/{self.store.pk}/")
        self.assertEqual(stored.data["directory_review_note"], "Add opening details.")
        self.assertEqual(self.client.post(submit, {"authorized_representative": True}, format="json").status_code, 200)
        self.client.force_authenticate(staff)
        with self.captureOnCommitCallbacks(execute=True):
            approved = self.client.post(decision, {"decision": "APPROVED"}, format="json")
        self.assertEqual(mail.outbox[0].to, [self.owner.email])
        self.assertIn("Your Mzansi listing is live", mail.outbox[0].subject)
        html, mime_type = mail.outbox[0].alternatives[0]
        self.assertEqual(mime_type, "text/html")
        self.assertIn("Your listing is approved", html)
        self.assertIn("View your public listing", html)
        self.assertIn("/kwazulu-natal/durban/professional-services/", mail.outbox[0].body)
        self.assertEqual(approved.status_code, 200, approved.data)
        self.assertEqual(len(approved.data["reviews"]), 2)
        self.store.vendor.refresh_from_db()
        self.assertEqual(self.store.vendor.verification_status, Vendor.VerificationStatus.NOT_SUBMITTED)
        self.assertEqual(self.store.vendor.status, Vendor.Status.DRAFT)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(f"/api/v1/stores/{self.store.slug}/").status_code, 200)

    def test_activity_counts_profile_contact_and_favorite_without_leaking_owner_scope(self):
        self.assertEqual(self.client.get(f"/api/v1/stores/{self.store.slug}/").status_code, 200)
        contact = f"/api/v1/directory/stores/{self.store.slug}/contact-event/"
        self.assertEqual(self.client.post(contact, {"channel": "phone"}, format="json").status_code, 204)
        self.client.force_authenticate(self.customer)
        favorite = f"/api/v1/directory/favorites/{self.store.slug}/"
        self.assertEqual(self.client.put(favorite).status_code, 204)
        self.assertEqual(self.client.put(favorite).status_code, 204)
        activity = "/api/v1/directory/dashboard/business/activity/?days=7"
        self.assertEqual(self.client.get(activity).data["totals"]["views"], 0)
        self.client.force_authenticate(self.owner)
        result = self.client.get(activity)
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(len(result.data["daily"]), 7)
        for metric in ("views", "contact_clicks", "favorites_added"):
            self.assertEqual(result.data["totals"][metric], 1)
