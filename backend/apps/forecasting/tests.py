import datetime
import io
from unittest import mock

import numpy as np
import pandas as pd
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase

from apps.businesses.models import Business
from apps.products.models import Product
from apps.sales.models import DailySales
from apps.sales.tests import make_user
from rest_framework.test import APIClient
from . import ml
from .models import ForecastResult
from .services import ForecastingService

MONDAY = pd.Timestamp("2024-01-01")


def synthetic_sales(series_count=20, weeks=120, seed=0):
    rng = np.random.default_rng(seed)
    days = pd.date_range(MONDAY, periods=weeks * 7, freq="D")
    day_of_year = days.dayofyear.to_numpy()
    weekday_factor = np.array([0.8, 0.9, 0.9, 1.0, 1.1, 1.3, 1.0])[days.weekday]
    frames = []
    for series_id in range(series_count):
        level = rng.uniform(2, 40)
        season = 1 + 0.4 * np.sin(2 * np.pi * (day_of_year + 20 * series_id) / 365)
        frames.append(
            pd.DataFrame(
                {"series_id": series_id, "date": days, "quantity": rng.poisson(level * season * weekday_factor)}
            )
        )
    return pd.concat(frames, ignore_index=True)


class WeeklyAggregationTests(SimpleTestCase):
    def test_weeks_without_sales_are_filled_with_zero(self):
        daily = pd.DataFrame(
            {"series_id": [1, 1], "date": [MONDAY, MONDAY + pd.Timedelta(weeks=2)], "quantity": [5, 3]}
        )

        weekly = ml.to_weekly(daily, as_of=MONDAY + pd.Timedelta(weeks=3))

        self.assertEqual(weekly["quantity"].tolist(), [5.0, 0.0, 3.0])

    def test_unfinished_week_is_left_out(self):
        daily = pd.DataFrame(
            {"series_id": [1, 1], "date": [MONDAY, MONDAY + pd.Timedelta(days=8)], "quantity": [5, 9]}
        )

        weekly = ml.to_weekly(daily, as_of=MONDAY + pd.Timedelta(days=9))

        self.assertEqual(weekly["week_start"].tolist(), [MONDAY])

    def test_series_that_stopped_selling_runs_up_to_the_last_complete_week(self):
        daily = pd.DataFrame({"series_id": [1, 2], "date": [MONDAY, MONDAY + pd.Timedelta(weeks=3)], "quantity": [4, 6]})

        weekly = ml.to_weekly(daily, as_of=MONDAY + pd.Timedelta(weeks=4))

        self.assertEqual(weekly[weekly["series_id"] == 1]["quantity"].tolist(), [4.0, 0.0, 0.0, 0.0])

    def test_empty_input_gives_empty_frame(self):
        weekly = ml.to_weekly(pd.DataFrame(columns=["series_id", "date", "quantity"]))

        self.assertTrue(weekly.empty)


class FeatureTests(SimpleTestCase):
    def test_features_of_a_week_do_not_depend_on_that_weeks_sales(self):
        weekly = ml.to_weekly(synthetic_sales(series_count=2, weeks=30))
        changed = weekly.copy()
        last_week = changed["week_start"].max()
        changed.loc[changed["week_start"] == last_week, "quantity"] += 1000

        original_rows = ml.build_features(weekly).query("week_start == @last_week")
        changed_rows = ml.build_features(changed).query("week_start == @last_week")

        pd.testing.assert_frame_equal(
            original_rows[ml.FEATURE_COLUMNS].reset_index(drop=True),
            changed_rows[ml.FEATURE_COLUMNS].reset_index(drop=True),
        )

    def test_rolling_windows_stay_inside_one_series(self):
        daily = pd.concat(
            [
                pd.DataFrame({"series_id": 1, "date": pd.date_range(MONDAY, periods=70), "quantity": 100}),
                pd.DataFrame({"series_id": 2, "date": pd.date_range(MONDAY, periods=70), "quantity": 1}),
            ]
        )

        features = ml.build_features(ml.to_weekly(daily))

        self.assertEqual(features[features["series_id"] == 2]["level"].dropna().unique().tolist(), [7.0])


class ForecastTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.sales = synthetic_sales()
        cls.output = ml.forecast(cls.sales)

    def test_model_beats_same_as_last_week(self):
        report = self.output.report

        self.assertIsNotNone(report)
        self.assertLess(report.model_wape, report.naive_wape)

    def test_one_forecast_per_series_for_the_week_after_the_data(self):
        predictions = self.output.predictions
        last_week = ml.to_weekly(self.sales)["week_start"].max()

        self.assertEqual(sorted(predictions["series_id"]), list(range(20)))
        self.assertTrue((predictions["week_start"] == last_week + pd.Timedelta(weeks=1)).all())
        self.assertTrue((predictions["method"] == "lightgbm").all())

    def test_intervals_are_ordered_and_non_negative(self):
        predictions = self.output.predictions

        self.assertTrue((predictions["lower"] >= 0).all())
        self.assertTrue((predictions["lower"] <= predictions["predicted"]).all())
        self.assertTrue((predictions["predicted"] <= predictions["upper"]).all())

    def test_confidence_is_between_zero_and_one(self):
        confidence = self.output.predictions["confidence"]

        self.assertTrue(confidence.between(0, 1).all())

    def test_new_product_gets_naive_fallback_without_blocking_the_others(self):
        last_day = self.sales["date"].max()
        new_product = pd.DataFrame(
            {"series_id": 99, "date": pd.date_range(last_day - pd.Timedelta(days=13), last_day), "quantity": 2}
        )

        predictions = ml.forecast(pd.concat([self.sales, new_product])).predictions.set_index("series_id")

        self.assertEqual(predictions.loc[99, "method"], "naive")
        self.assertEqual(predictions.loc[99, "predicted"], 14)
        self.assertEqual(predictions.loc[99, "confidence"], 0)
        self.assertTrue(pd.isna(predictions.loc[99, "upper"]))
        self.assertEqual((predictions["method"] == "lightgbm").sum(), 20)

    def test_too_little_data_gives_everyone_the_naive_fallback(self):
        output = ml.forecast(synthetic_sales(series_count=2, weeks=10))

        self.assertIsNone(output.report)
        self.assertEqual(len(output.predictions), 2)
        self.assertTrue((output.predictions["method"] == "naive").all())

    def test_model_that_loses_to_last_week_is_replaced_by_last_week(self):
        report = ml.backtest(ml.build_features(ml.to_weekly(self.sales)))
        report.model_wape = report.naive_wape + 0.01
        weekly = ml.to_weekly(self.sales)
        last_week = weekly[weekly["week_start"] == weekly["week_start"].max()].set_index("series_id")["quantity"]

        with mock.patch.object(ml, "backtest", return_value=report):
            predictions = ml.forecast(self.sales).predictions.set_index("series_id")

        self.assertTrue((predictions["method"] == "last_week").all())
        pd.testing.assert_series_equal(predictions["predicted"], last_week, check_names=False, check_index_type=False)
        self.assertTrue(predictions["upper"].isna().all())
        expected = (1 - report.per_series.set_index("series_id")["naive_wape"]).clip(0, 1)
        pd.testing.assert_series_equal(predictions["confidence"], expected, check_names=False, check_index_type=False)

    def test_no_sales_gives_no_forecasts(self):
        output = ml.forecast(pd.DataFrame(columns=["series_id", "date", "quantity"]))

        self.assertTrue(output.predictions.empty)
        self.assertIsNone(output.report)


class SmallBusinessTests(TestCase):
    def sell(self, business, product, start, days, units, vary=0, spread=5):
        DailySales.objects.bulk_create(
            DailySales(
                business=business,
                product=product,
                date=start + datetime.timedelta(days=day),
                units=units + (day + vary) % spread,
                revenue=units + (day + vary) % spread,
            )
            for day in range(days)
        )

    def test_a_business_with_little_data_gets_a_fallback_and_does_not_block_another(self):
        start = datetime.date(2024, 1, 1)
        established = Business.objects.create(name="Established shop")
        products = [
            Product.objects.create(name=f"Item {i}", category="Food", price=1, current_stock=100, business=established)
            for i in range(8)
        ]
        for i, product in enumerate(products):
            self.sell(established, product, start, 40 * 7, 1, vary=i)
        newcomer = Business.objects.create(name="New shop")
        new_product = Product.objects.create(name="New item", category="Food", price=1, current_stock=10, business=newcomer)
        self.sell(newcomer, new_product, start + datetime.timedelta(days=40 * 7 - 14), 14, 3, spread=1)

        call_command("run_forecast")

        forecasts = {f.product_id: f for f in ForecastResult.objects.all()}
        self.assertEqual(set(forecasts), {p.id for p in products} | {new_product.id})
        self.assertIsNotNone(forecasts[products[0].id].upper_bound)
        self.assertEqual(forecasts[new_product.id].predicted_quantity, 21)
        self.assertIsNone(forecasts[new_product.id].upper_bound)
        self.assertEqual(forecasts[new_product.id].confidence_score, 0)

    def test_one_business_never_changes_what_another_is_forecast(self):
        start = datetime.date(2024, 1, 1)
        quiet, busy = (Business.objects.create(name=name) for name in ("Quiet", "Busy"))
        quiet_product = Product.objects.create(name="Tea", category="Food", price=1, current_stock=1, business=quiet)
        busy_product = Product.objects.create(name="Tea", category="Food", price=1, current_stock=1, business=busy)
        self.sell(quiet, quiet_product, start, 6 * 7, 2)

        ForecastingService.run_for_business(quiet)
        alone = ForecastResult.objects.get(product=quiet_product).predicted_quantity
        self.sell(busy, busy_product, start, 6 * 7, 500)
        ForecastingService.run_for_business(busy)
        ForecastingService.run_for_business(quiet)

        self.assertEqual(ForecastResult.objects.get(product=quiet_product).predicted_quantity, alone)

    def test_evaluate_needs_a_business_or_a_csv(self):
        with self.assertRaises(CommandError):
            call_command("evaluate_forecast")


class RunForBusinessTests(TestCase):
    start = datetime.date(2017, 1, 2)
    weeks = 40

    def setUp(self):
        self.shop = Business.objects.create(name="Imported shop")
        self.products = [
            Product.objects.create(name=f"Item {i}", category="Imported", price=2, current_stock=0, business=self.shop)
            for i in range(8)
        ]
        DailySales.objects.bulk_create([
            DailySales(
                business=self.shop,
                product=product,
                date=self.start + datetime.timedelta(days=day),
                units=1 + (day + i) % 5,
                revenue=2 * (1 + (day + i) % 5),
            )
            for day in range(self.weeks * 7)
            for i, product in enumerate(self.products)
        ])

    def test_forecasts_the_week_after_the_data_not_after_today(self):
        created = ForecastingService.run_for_business(self.shop)

        self.assertEqual(created, len(self.products))
        expected_week = self.start + datetime.timedelta(weeks=self.weeks)
        self.assertEqual(
            set(ForecastResult.objects.values_list("week_start", flat=True)),
            {expected_week},
        )
        self.assertTrue(all(f.predicted_quantity > 0 for f in ForecastResult.objects.all()))

    def test_other_businesses_sales_are_not_used(self):
        other = Business.objects.create(name="Empty shop")

        self.assertEqual(ForecastingService.run_for_business(other), 0)
        self.assertFalse(ForecastResult.objects.exists())

    def test_run_endpoint_returns_the_number_of_forecasts_and_list_shows_names(self):
        client = APIClient()
        client.force_authenticate(make_user("owner", self.shop))

        run = client.post("/api/forecasting/results/run/")
        listing = client.get("/api/forecasting/results/", {"product_id": self.products[0].id})

        self.assertEqual(run.status_code, 200)
        self.assertEqual(run.data, {"forecasts_created": len(self.products)})
        result = listing.data["results"][0]
        self.assertEqual(result["product_name"], "Item 0")
        self.assertEqual(result["product_price"], "2.00")
        self.assertEqual(
            result["target_date"],
            (self.start + datetime.timedelta(weeks=self.weeks)).isoformat(),
        )

    def test_rerun_updates_the_existing_forecasts_instead_of_adding_new_ones(self):
        ForecastingService.run_for_business(self.shop)
        first = ForecastResult.objects.get(product=self.products[0])
        ForecastResult.objects.filter(id=first.id).update(predicted_quantity=0)

        ForecastingService.run_for_business(self.shop)

        self.assertEqual(ForecastResult.objects.count(), len(self.products))
        rerun = ForecastResult.objects.get(product=self.products[0])
        self.assertEqual(rerun.id, first.id)
        self.assertEqual(rerun.predicted_quantity, first.predicted_quantity)
        self.assertGreater(rerun.generated_at, first.generated_at)


class RunForecastCommandTests(TestCase):
    start = datetime.date(2017, 1, 2)

    def shop_with_sales(self, name, weeks=12):
        shop = Business.objects.create(name=name)
        product = Product.objects.create(name="Item", category="Imported", price=2, current_stock=0, business=shop)
        DailySales.objects.bulk_create([
            DailySales(business=shop, product=product, date=self.start + datetime.timedelta(days=day), units=3, revenue=6)
            for day in range(weeks * 7)
        ])
        return shop

    def run_command(self, *args):
        out = io.StringIO()
        with self.assertLogs("apps.forecasting.run_forecast", "INFO") as logs:
            call_command("run_forecast", *args, stdout=out)
        return out.getvalue(), "\n".join(logs.output)

    def test_forecasts_every_business_with_sales_and_logs_instead_of_printing(self):
        first = self.shop_with_sales("First")
        second = self.shop_with_sales("Second")
        Business.objects.create(name="No sales")

        out, logs = self.run_command()

        self.assertEqual(out, "")
        self.assertEqual(
            set(ForecastResult.objects.values_list("product__business_id", flat=True)), {first.id, second.id}
        )
        self.assertIn("Forecast finished for 2 businesses", logs)

    def test_business_option_forecasts_only_that_business(self):
        first = self.shop_with_sales("First")
        self.shop_with_sales("Second")

        self.run_command("--business", str(first.id))

        self.assertEqual(set(ForecastResult.objects.values_list("product__business_id", flat=True)), {first.id})

    def test_unknown_business_is_an_error(self):
        with self.assertRaisesMessage(CommandError, "Business 999 does not exist"):
            call_command("run_forecast", "--business", "999")

    def test_one_failing_business_does_not_stop_the_others_but_the_command_fails(self):
        broken = self.shop_with_sales("Broken")
        healthy = self.shop_with_sales("Healthy")
        real_run = ForecastingService.run_for_business

        def run(business):
            if business.id == broken.id:
                raise RuntimeError("boom")
            return real_run(business)

        with mock.patch.object(ForecastingService, "run_for_business", side_effect=run):
            with self.assertLogs("apps.forecasting.run_forecast", "ERROR"):
                with self.assertRaisesMessage(CommandError, f"Forecast failed for 1 of 2 businesses: [{broken.id}]"):
                    call_command("run_forecast")

        self.assertEqual(set(ForecastResult.objects.values_list("product__business_id", flat=True)), {healthy.id})


class LatestForecastApiTests(TestCase):
    week_1 = datetime.date(2026, 11, 2)
    week_2 = datetime.date(2026, 11, 9)

    def setUp(self):
        self.shop = Business.objects.create(name="Shop")
        self.milk = self.product("Milk", self.shop)
        self.bread = self.product("Bread", self.shop)
        self.legacy = self.product("Legacy", self.shop)
        self.forecast(self.milk, None, 5)
        self.forecast(self.milk, self.week_1, 10)
        self.forecast(self.milk, self.week_2, 20)
        self.forecast(self.bread, self.week_1, 30)
        self.forecast(self.legacy, None, 40)

        other_shop = Business.objects.create(name="Other shop")
        self.other_product = self.product("Cheese", other_shop)
        self.forecast(self.other_product, self.week_2, 50)

        self.client = APIClient()
        self.client.force_authenticate(make_user("owner", self.shop))

    @staticmethod
    def product(name, business):
        return Product.objects.create(name=name, category="Food", price=1, current_stock=0, business=business)

    @staticmethod
    def forecast(product, week_start, quantity):
        return ForecastResult.objects.create(
            product=product,
            week_start=week_start,
            predicted_quantity=quantity,
            horizon=ForecastResult.HorizonOptions.ONE_WEEK,
            confidence_score=0.9,
        )

    def test_product_id_returns_only_the_newest_week(self):
        response = self.client.get("/api/forecasting/results/", {"product_id": self.milk.id})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["predicted_quantity"], 20)
        self.assertEqual(response.data["results"][0]["target_date"], self.week_2.isoformat())

    def test_list_returns_one_forecast_per_product_of_this_shop_only(self):
        response = self.client.get("/api/forecasting/results/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [(r["product_name"], r["predicted_quantity"]) for r in response.data["results"]],
            [("Bread", 30), ("Legacy", 40), ("Milk", 20)],
        )

    def test_list_is_paginated(self):
        response = self.client.get("/api/forecasting/results/", {"page_size": 2})

        self.assertEqual(response.data["count"], 3)
        self.assertEqual(len(response.data["results"]), 2)
        self.assertIsNotNone(response.data["next"])

    def test_another_shops_product_is_not_found(self):
        response = self.client.get("/api/forecasting/results/", {"product_id": self.other_product.id})

        self.assertEqual(response.status_code, 404)

    def test_non_numeric_product_id_is_rejected(self):
        response = self.client.get("/api/forecasting/results/", {"product_id": "abc"})

        self.assertEqual(response.status_code, 400)
