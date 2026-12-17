import datetime
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase

from apps.businesses.models import Business
from apps.products.models import Product
from apps.sales.models import DailySales
from .management.commands import schedule_forecast
from .models import ForecastResult
from .services import ForecastingService

UTC = datetime.timezone.utc


class NextRunTests(SimpleTestCase):
    def test_picks_the_coming_monday_morning(self):
        wednesday = datetime.datetime(2026, 12, 9, 10, 30, tzinfo=UTC)
        self.assertEqual(
            schedule_forecast.next_run(wednesday, weekday=0, hour=3),
            datetime.datetime(2026, 12, 14, 3, 0, tzinfo=UTC),
        )

    def test_same_day_before_the_hour_runs_today(self):
        monday_early = datetime.datetime(2026, 12, 7, 1, 0, tzinfo=UTC)
        self.assertEqual(
            schedule_forecast.next_run(monday_early, weekday=0, hour=3),
            datetime.datetime(2026, 12, 7, 3, 0, tzinfo=UTC),
        )

    def test_same_day_after_the_hour_waits_a_week(self):
        monday_late = datetime.datetime(2026, 12, 7, 3, 0, tzinfo=UTC)
        self.assertEqual(
            schedule_forecast.next_run(monday_late, weekday=0, hour=3),
            datetime.datetime(2026, 12, 14, 3, 0, tzinfo=UTC),
        )


class SchedulerLoopTests(SimpleTestCase):
    def test_a_failed_run_does_not_stop_the_scheduler(self):
        runs = []

        def run_forecast(name):
            runs.append(name)
            if len(runs) == 1:
                raise CommandError("boom")

        sleeps = [None, None, KeyboardInterrupt()]
        with mock.patch.object(schedule_forecast, "call_command", side_effect=run_forecast), \
                mock.patch.object(schedule_forecast.time, "sleep", side_effect=sleeps):
            call_command("schedule_forecast")

        self.assertEqual(runs, ["run_forecast", "run_forecast"])


class FailedRunKeepsForecastsTests(TestCase):
    start = datetime.date(2024, 1, 1)

    def setUp(self):
        self.shop = Business.objects.create(name="Shop")
        self.product = Product.objects.create(name="Tea", category="Food", price=1, current_stock=5, business=self.shop)
        DailySales.objects.bulk_create(
            DailySales(business=self.shop, product=self.product, date=self.start + datetime.timedelta(days=d), units=2 + d % 3, revenue=1)
            for d in range(8 * 7)
        )
        ForecastingService.run_for_business(self.shop)
        self.before = list(ForecastResult.objects.values_list("id", "predicted_quantity", "week_start"))

    def test_a_crash_while_forecasting_changes_nothing(self):
        DailySales.objects.create(business=self.shop, product=self.product, date=self.start + datetime.timedelta(days=60), units=9, revenue=1)
        with mock.patch("apps.forecasting.services.ml.forecast", side_effect=RuntimeError("model crashed")):
            with self.assertRaises(CommandError):
                call_command("run_forecast")

        self.assertEqual(list(ForecastResult.objects.values_list("id", "predicted_quantity", "week_start")), self.before)

    def test_a_crash_while_saving_rolls_the_new_forecasts_back(self):
        DailySales.objects.create(business=self.shop, product=self.product, date=self.start + datetime.timedelta(days=60), units=9, revenue=1)
        with mock.patch("apps.forecasting.services.InventoryService.refresh", side_effect=RuntimeError("disk full")):
            with self.assertRaises(CommandError):
                call_command("run_forecast")

        self.assertEqual(list(ForecastResult.objects.values_list("id", "predicted_quantity", "week_start")), self.before)
