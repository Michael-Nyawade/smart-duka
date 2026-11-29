from datetime import datetime, timezone as dt_timezone
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Shop
from sales.models import Sale


class DashboardTodayUsesLocalTimeTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.shop = Shop.objects.create(name="Local Time Shop", owner_name="Owner")

        cls.user = User.objects.create_user(
            username="tz_admin",
            password="testpass123!",
        )
        cls.user.userprofile.shop = cls.shop
        cls.user.userprofile.role = "ADMIN"
        cls.user.userprofile.save()

        # 22:30 UTC on 29 Nov is 01:30 on 30 Nov in Nairobi (UTC+3).
        Sale.objects.create(
            shop=cls.shop,
            payment_method="CASH",
            created_at=datetime(2026, 11, 29, 22, 30, tzinfo=dt_timezone.utc),
        )

        # 20:30 UTC on 29 Nov is 23:30 on 29 Nov in Nairobi: still "yesterday".
        Sale.objects.create(
            shop=cls.shop,
            payment_method="CASH",
            created_at=datetime(2026, 11, 29, 20, 30, tzinfo=dt_timezone.utc),
        )

    def test_today_starts_at_local_midnight_not_utc_midnight(self):
        self.client.force_login(self.user)

        # "Now" is 08:00 on 30 Nov in Nairobi (05:00 UTC).
        fake_now = datetime(2026, 11, 30, 5, 0, tzinfo=dt_timezone.utc)

        with patch("django.utils.timezone.now", return_value=fake_now):
            response = self.client.get(reverse("dashboard"))

        # Only the 01:30 sale belongs to 30 Nov in Nairobi.
        self.assertEqual(response.context["total_sales_count"], 1)