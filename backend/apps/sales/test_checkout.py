import threading
import time
from decimal import Decimal
from unittest import mock

from django.db import connection
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.businesses.models import Business
from apps.products.models import Product, StockLog
from apps.users.models import BusinessUser, User
from .models import DailySales, Order, OrderLine
from .services import SalesService


def make_product(business, name, stock):
    return Product.objects.create(business=business, name=name, category="Food", price=Decimal("2.50"), current_stock=stock)


class CheckoutApiTests(TestCase):
    def setUp(self):
        self.business = Business.objects.create(name="Shop")
        user = User.objects.create_user(
            username="cashier", email="cashier@example.com", password="pass12345!", first_name="Test", last_name="User"
        )
        BusinessUser.objects.create(user=user, business=self.business, role=BusinessUser.Roles.OWNER)
        user.active_business = self.business
        user.save(update_fields=["active_business"])
        self.client = APIClient()
        self.client.force_authenticate(user)
        self.tea = make_product(self.business, "Tea", 10)
        self.jam = make_product(self.business, "Jam", 1)

    def checkout(self, items, payment_method="CASH"):
        return self.client.post(
            "/api/sales/checkout/", {"payment_method": payment_method, "items": items}, format="json"
        )

    def assert_nothing_saved(self):
        for model in (Order, OrderLine, StockLog, DailySales):
            self.assertFalse(model.objects.exists(), model.__name__)
        self.tea.refresh_from_db()
        self.assertEqual(self.tea.current_stock, 10)

    def test_invalid_payment_method_is_rejected(self):
        response = self.checkout([{"product_id": self.tea.id, "quantity": 1}], payment_method="GOLD")
        self.assertEqual(response.status_code, 400)
        self.assert_nothing_saved()

    def test_empty_items_are_rejected(self):
        self.assertEqual(self.checkout([]).status_code, 400)
        self.assert_nothing_saved()

    def test_insufficient_stock_rolls_back_the_whole_order(self):
        response = self.checkout(
            [{"product_id": self.tea.id, "quantity": 2}, {"product_id": self.jam.id, "quantity": 2}]
        )
        self.assertEqual(response.status_code, 400)
        self.assert_nothing_saved()

    def test_sales_update_stock_and_add_up_in_daily_sales(self):
        for _ in range(2):
            self.assertEqual(self.checkout([{"product_id": self.tea.id, "quantity": 3}]).status_code, 201)

        self.tea.refresh_from_db()
        self.assertEqual(self.tea.current_stock, 4)
        self.assertEqual(StockLog.objects.filter(product=self.tea, quantity_changed=-3).count(), 2)
        day = DailySales.objects.get(product=self.tea)
        self.assertEqual((day.date, day.units, day.revenue), (timezone.localdate(), 6, Decimal("15.00")))


class ConcurrentCheckoutTests(TransactionTestCase):
    def test_only_one_of_two_sales_of_the_last_item_succeeds(self):
        business = Business.objects.create(name="Shop")
        product = make_product(business, "Last one", 1)
        results = []
        barrier = threading.Barrier(2)
        original_save = Product.save

        def slow_save(instance, *args, **kwargs):
            time.sleep(0.5)
            original_save(instance, *args, **kwargs)

        def sell():
            try:
                barrier.wait(timeout=10)
                SalesService().process_checkout(business, [{"product_id": product.id, "quantity": 1}], "CASH")
                results.append("sold")
            except ValidationError:
                results.append("rejected")
            finally:
                connection.close()

        with mock.patch.object(Product, "save", slow_save):
            threads = [threading.Thread(target=sell) for _ in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=30)

        self.assertEqual(sorted(results), ["rejected", "sold"])
        self.assertEqual(Order.objects.count(), 1)
        product.refresh_from_db()
        self.assertEqual(product.current_stock, 0)
