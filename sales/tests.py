from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from core.models import Shop
from inventory.models import Category, Product
from sales.models import CreditPayment, Customer, Sale
from services.sale_service import SaleService


class SaleServicePaymentRulesTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.shop = Shop.objects.create(name="Test Shop", owner_name="Owner")
        category = Category.objects.create(name="General")

        cls.product = Product.objects.create(
            shop=cls.shop,
            category=category,
            name="Test Product",
            sku="TEST-0001",
            buying_price=100,
            selling_price=150,
            stock_quantity=10,
        )

        cls.customer = Customer.objects.create(
            shop=cls.shop,
            name="Test Customer",
        )

    def _cart(self, qty=1):
        return {
            str(self.product.pk): {
                "name": self.product.name,
                "qty": qty,
                "price": 150.0,
            }
        }

    def test_credit_sale_without_customer_is_rejected(self):
        with self.assertRaises(ValidationError):
            SaleService.create_sale(
                shop=self.shop,
                customer=None,
                payment_method="CREDIT",
                cart=self._cart(),
            )

        self.assertEqual(Sale.objects.count(), 0)

    def test_credit_sale_with_customer_succeeds(self):
        sale = SaleService.create_sale(
            shop=self.shop,
            customer=self.customer,
            payment_method="CREDIT",
            cart=self._cart(),
        )

        self.assertEqual(sale.payment_method, "CREDIT")
        self.assertEqual(sale.customer, self.customer)

    def test_cash_sale_without_customer_still_works(self):
        sale = SaleService.create_sale(
            shop=self.shop,
            customer=None,
            payment_method="CASH",
            cart=self._cart(),
        )

        self.assertEqual(sale.payment_method, "CASH")
        self.assertIsNone(sale.customer)

    def test_invalid_payment_method_is_rejected(self):
        with self.assertRaises(ValidationError):
            SaleService.create_sale(
                shop=self.shop,
                customer=None,
                payment_method="BARTER",
                cart=self._cart(),
            )

        self.assertEqual(Sale.objects.count(), 0)


class CustomerPagesTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.shop = Shop.objects.create(name="Customer Page Shop", owner_name="Owner")

        cls.user = User.objects.create_user(
            username="customer_pages_admin",
            password="testpass123!",
        )
        cls.user.userprofile.shop = cls.shop
        cls.user.userprofile.role = "ADMIN"
        cls.user.userprofile.save()

        category, _ = Category.objects.get_or_create(name="Beverages")

        cls.product = Product.objects.create(
            shop=cls.shop,
            category=category,
            name="Receipt Product",
            sku="CP-0001",
            buying_price=100,
            selling_price=150,
            stock_quantity=10,
        )

        cls.customer = Customer.objects.create(
            shop=cls.shop,
            name="Credit Customer",
        )

        # One credit sale of 2 x 150 = 300 owed by the customer.
        cls.sale = SaleService.create_sale(
            shop=cls.shop,
            customer=cls.customer,
            payment_method="CREDIT",
            cart={
                str(cls.product.pk): {
                    "name": cls.product.name,
                    "qty": 2,
                    "price": 150.0,
                }
            },
            user=cls.user,
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_customer_detail_shows_balance_and_sale(self):
        response = self.client.get(reverse("customer_detail", args=[self.customer.pk]))

        self.assertContains(response, "Credit Customer")
        self.assertContains(response, "300.00")
        self.assertContains(response, self.sale.receipt_number)

    def test_recording_a_payment_reduces_the_balance(self):
        response = self.client.post(
            reverse("add_payment", args=[self.customer.pk]),
            {"amount": "100", "notes": "M-Pesa"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.customer.credit_payments.count(), 1)
        self.assertEqual(self.customer.outstanding_balance(), Decimal("200"))

    def test_invalid_payment_amounts_are_rejected_without_crashing(self):
        for bad_amount in ["0", "-50", "abc", ""]:
            with self.subTest(amount=bad_amount):
                response = self.client.post(
                    reverse("add_payment", args=[self.customer.pk]),
                    {"amount": bad_amount, "notes": ""},
                )

                self.assertEqual(response.status_code, 200)

        self.assertEqual(CreditPayment.objects.count(), 0)

    def test_payment_larger_than_the_balance_is_rejected(self):
        response = self.client.post(
            reverse("add_payment", args=[self.customer.pk]),
            {"amount": "500", "notes": ""},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "more than the outstanding balance")
        self.assertEqual(CreditPayment.objects.count(), 0)

    def test_receipt_shows_shop_name_and_never_shows_profit(self):
        response = self.client.get(
            reverse("sale-receipt", args=[self.sale.receipt_number])
        )

        self.assertContains(response, "Customer Page Shop")
        self.assertContains(response, "Receipt Product")
        self.assertNotContains(response, "Profit")