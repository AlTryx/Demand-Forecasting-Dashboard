import io
from unittest import mock

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.users.models import User
from core import exchange

XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref">
  <Cube><Cube time="2026-12-07"><Cube currency="USD" rate="1.1650"/><Cube currency="JPY" rate="170.00"/></Cube></Cube>
</gesmes:Envelope>"""


class ExchangeRateTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.client = APIClient()
        self.client.force_authenticate(
            User.objects.create_user(
                username="fx", email="fx@example.com", password="pass12345!", first_name="Test", last_name="User"
            )
        )

    def get(self):
        return self.client.get("/api/exchange-rate/")

    def test_returns_the_ecb_rate_and_fetches_it_once(self):
        with mock.patch.object(exchange, "urlopen", return_value=io.BytesIO(XML)) as fetch:
            first, second = self.get(), self.get()

        self.assertEqual(first.data, {"base": "EUR", "quote": "USD", "rate": 1.165, "date": "2026-12-07"})
        self.assertEqual(second.data, first.data)
        fetch.assert_called_once()

    def test_keeps_the_last_known_rate_when_the_ecb_is_down(self):
        with mock.patch.object(exchange, "urlopen", return_value=io.BytesIO(XML)):
            self.get()
        cache.delete(exchange.FRESH_KEY)

        with mock.patch.object(exchange, "urlopen", side_effect=OSError("down")):
            response = self.get()

        self.assertEqual(response.data["rate"], 1.165)

    def test_returns_503_without_any_rate(self):
        with mock.patch.object(exchange, "urlopen", side_effect=OSError("down")):
            self.assertEqual(self.get().status_code, 503)

    def test_anonymous_user_is_rejected(self):
        self.assertEqual(APIClient().get("/api/exchange-rate/").status_code, 401)
