import datetime
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.businesses.models import Business
from apps.forecasting.services import ForecastingService
from apps.products.models import Product
from apps.sales.models import DailySales
from apps.users.models import BusinessUser, User
from .models import Inventory


class InventoryTests(TestCase):
    def setUp(self):
        self.business = Business.objects.create(name="Shop")
        user = User.objects.create_user(
            username="owner", email="owner@example.com", password="pass12345!", first_name="Test", last_name="User"
        )
        BusinessUser.objects.create(user=user, business=self.business, role=BusinessUser.Roles.OWNER)
        user.active_business = self.business
        user.save(update_fields=["active_business"])
        self.client = APIClient()
        self.client.force_authenticate(user)
        self.low = self.add_product("Low", stock=2)
        self.full = self.add_product("Full", stock=500)

    def add_product(self, name, stock):
        product = Product.objects.create(
            business=self.business, name=name, category="Food", price=Decimal("2.00"), current_stock=stock
        )
        start = datetime.date(2026, 10, 5)
        DailySales.objects.bulk_create(
            DailySales(business=self.business, product=product, date=start + datetime.timedelta(days=d), units=1, revenue=2)
            for d in range(14)
        )
        return product

    def items(self):
        response = self.client.get("/api/inventory/results/")
        self.assertEqual(response.status_code, 200)
        return {item["product_name"]: item for item in response.data["results"]}

    def test_forecast_run_creates_one_row_per_product_and_reruns_do_not_duplicate(self):
        ForecastingService.run_for_business(self.business)
        ForecastingService.run_for_business(self.business)

        self.assertEqual(Inventory.objects.count(), 2)
        low = Inventory.objects.get(product=self.low)
        self.assertEqual((low.days_of_stock_left, low.recommended_reorder_quantity), (2, 5))

    def test_list_shows_status_and_follows_current_stock(self):
        ForecastingService.run_for_business(self.business)
        items = self.items()
        self.assertEqual(items["Low"]["status"], "STOCKOUT_RISK")
        self.assertEqual(items["Low"]["recommended_reorder_quantity"], 5)
        self.assertEqual(items["Full"]["status"], "OVERSTOCK")

        Product.objects.filter(pk=self.low.pk).update(current_stock=20)
        low = self.items()["Low"]
        self.assertEqual((low["status"], low["days_of_stock_left"], low["recommended_reorder_quantity"]), ("OK", 20, 0))

    def test_overview_counts_risks_and_capital(self):
        ForecastingService.run_for_business(self.business)
        response = self.client.get("/api/inventory/results/overview/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["stockouts_at_risk_count"], 1)
        self.assertEqual(response.data["total_capital_required"], Decimal("10.00"))
