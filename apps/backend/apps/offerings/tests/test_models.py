from django.test import TestCase

from apps.offerings.models import Offering


class OfferingModelTests(TestCase):

    def test_offering_types_exist(self):
        self.assertIn(
            Offering
            .OfferingType
            .PHYSICAL_PRODUCT,
            Offering
            .OfferingType
            .values,
        )

        self.assertIn(
            Offering
            .OfferingType
            .SERVICE,
            Offering
            .OfferingType
            .values,
        )

        self.assertIn(
            Offering
            .OfferingType
            .BOOKABLE_SERVICE,
            Offering
            .OfferingType
            .values,
        )

        self.assertIn(
            Offering
            .OfferingType
            .RENTAL,
            Offering
            .OfferingType
            .values,
        )

        self.assertIn(
            Offering
            .OfferingType
            .DIGITAL_PRODUCT,
            Offering
            .OfferingType
            .values,
        )