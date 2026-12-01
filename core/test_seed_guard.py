from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connections
from django.test import TestCase, override_settings

from core.models import Shop


class SeedTestDataGuardTests(TestCase):

    def setUp(self):
        self.shop = Shop.objects.create(name="Must Survive", owner_name="Owner")

    @override_settings(DEBUG=False)
    def test_refuses_to_run_when_debug_is_off(self):
        with self.assertRaises(CommandError):
            call_command("seed_test_data")

        self.assertTrue(Shop.objects.filter(pk=self.shop.pk).exists())

    @override_settings(DEBUG=True)
    def test_refuses_non_sqlite_database_without_explicit_flag(self):
        with patch.object(connections["default"], "vendor", "postgresql"):
            with self.assertRaises(CommandError):
                call_command("seed_test_data")

        self.assertTrue(Shop.objects.filter(pk=self.shop.pk).exists())