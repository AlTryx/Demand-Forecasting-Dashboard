import logging
from decimal import Decimal
from urllib.request import urlopen
from xml.etree import ElementTree

from django.core.cache import cache
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

ECB_DAILY_RATES_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
FRESH_KEY = "exchange:eur-usd:fresh"
LAST_KNOWN_KEY = "exchange:eur-usd:last-known"
FAILED_KEY = "exchange:eur-usd:failed"
FRESH_SECONDS = 6 * 60 * 60
RETRY_SECONDS = 5 * 60

logger = logging.getLogger(__name__)


class ExchangeRateUnavailable(APIException):
    status_code = 503
    default_detail = "The exchange rate is not available right now."
    default_code = "exchange_rate_unavailable"


def parse_usd_rate(xml: bytes) -> dict:
    day = next(node for node in ElementTree.fromstring(xml).iter() if "time" in node.attrib)
    usd = next(node for node in day if node.get("currency") == "USD")
    rate = Decimal(usd.get("rate"))
    if rate <= 0:
        raise ValueError(f"Invalid USD rate: {rate}")
    return {"base": "EUR", "quote": "USD", "rate": float(rate), "date": day.get("time")}


def get_eur_usd_rate() -> dict:
    fresh = cache.get(FRESH_KEY)
    if fresh:
        return fresh

    if not cache.get(FAILED_KEY):
        try:
            with urlopen(ECB_DAILY_RATES_URL, timeout=5) as response:
                rate = parse_usd_rate(response.read())
        except Exception:
            logger.warning("Could not fetch the ECB exchange rate", exc_info=True)
            cache.set(FAILED_KEY, True, RETRY_SECONDS)
        else:
            cache.set(FRESH_KEY, rate, FRESH_SECONDS)
            cache.set(LAST_KNOWN_KEY, rate, None)
            return rate

    last_known = cache.get(LAST_KNOWN_KEY)
    if last_known:
        return last_known
    raise ExchangeRateUnavailable()


class ExchangeRateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses=inline_serializer(
            "ExchangeRate",
            {
                "base": serializers.CharField(),
                "quote": serializers.CharField(),
                "rate": serializers.FloatField(),
                "date": serializers.DateField(),
            },
        ),
        description="Daily EUR to USD reference rate from the European Central Bank. Stored amounts are in EUR.",
    )
    def get(self, request):
        return Response(get_eur_usd_rate())
