from django.test import TestCase
from rest_framework.test import APIClient

from apps.businesses.models import Business
from apps.products.models import Product
from apps.users.models import BusinessUser, User


class RolePermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.business = Business.objects.create(name="Shop")
        cls.users = {}
        for role in BusinessUser.Roles.values:
            user = User.objects.create_user(
                username=role,
                email=f"{role}@example.com",
                password="pass12345!",
                first_name="Test",
                last_name="User",
                active_business=cls.business,
            )
            BusinessUser.objects.create(user=user, business=cls.business, role=role)
            cls.users[role] = user
        cls.product = Product.objects.create(
            business=cls.business, name="Tea", category="Drinks", price=2, current_stock=10
        )

    def client_for(self, role):
        client = APIClient()
        client.force_authenticate(self.users[role])
        return client

    def manager_requests(self):
        detail = f"/api/products/{self.product.id}/"
        return [
            ("post", "/api/products/", {}),
            ("put", detail, {}),
            ("patch", detail, {"name": "Green tea"}),
            ("delete", detail, None),
            ("post", "/api/sales/imports/", {}),
            ("post", "/api/forecasting/results/run/", {}),
        ]

    def everyone_requests(self):
        detail = f"/api/products/{self.product.id}/"
        return [
            ("get", "/api/products/", None),
            ("get", detail, None),
            ("get", "/api/analytics/summary/", None),
            ("get", "/api/inventory/results/", None),
            ("get", "/api/forecasting/results/", None),
            ("post", f"{detail}increase_stock/", {"amount": 1, "reason": "RESTOCK"}),
            ("post", "/api/sales/checkout/", {"payment_method": "CASH", "items": [{"product_id": self.product.id, "quantity": 1}]}),
        ]

    def send(self, role, method, url, data):
        options = {} if "imports" in url else {"format": "json"}
        return getattr(self.client_for(role), method)(url, data, **options)

    def test_employee_cannot_manage(self):
        for method, url, data in self.manager_requests():
            with self.subTest(method=method, url=url):
                self.assertEqual(self.send("employee", method, url, data).status_code, 403)
        self.product.refresh_from_db()
        self.assertEqual(self.product.name, "Tea")

    def test_owner_and_manager_can_manage(self):
        for role in ("owner", "manager"):
            for method, url, data in self.manager_requests():
                if method == "delete":
                    continue
                with self.subTest(role=role, method=method, url=url):
                    self.assertNotEqual(self.send(role, method, url, data).status_code, 403)

    def test_every_role_can_view_sell_and_adjust_stock(self):
        for role in BusinessUser.Roles.values:
            for method, url, data in self.everyone_requests():
                with self.subTest(role=role, url=url):
                    self.assertLess(self.send(role, method, url, data).status_code, 300)
