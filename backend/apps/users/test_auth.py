from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.users.models import User

PASSWORD = "Str0ng!passphrase"


class AuthHardeningTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.client = APIClient()
        User.objects.create_user(
            username="sam", email="sam@example.com", password=PASSWORD, first_name="Sam", last_name="Lee"
        )

    def login(self, password=PASSWORD):
        return self.client.post("/api/token/", {"username": "sam", "password": password}, format="json")

    def register(self, password):
        return self.client.post(
            "/api/user/registration/",
            {"username": "new", "email": "new@example.com", "password": password, "first_name": "N", "last_name": "U"},
            format="json",
        )

    def test_login_is_rate_limited(self):
        for _ in range(5):
            self.assertEqual(self.login("wrong").status_code, 401)
        self.assertEqual(self.login().status_code, 429)

    def test_logout_invalidates_the_refresh_token(self):
        refresh = self.login().data["refresh"]
        self.assertEqual(self.client.post("/api/token/logout/", {"refresh": refresh}, format="json").status_code, 200)
        response = self.client.post("/api/token/refresh/", {"refresh": refresh}, format="json")
        self.assertEqual(response.status_code, 401)

    def test_weak_passwords_are_rejected(self):
        for password in ("Sh0rt!", "nocapital1!", "NoNumber!!", "NoSpecial11", "Password1!"):
            with self.subTest(password=password):
                response = self.register(password)
                self.assertEqual(response.status_code, 400)
                self.assertIn("password", response.data)

    def test_strong_password_is_accepted(self):
        self.assertEqual(self.register(PASSWORD).status_code, 201)
