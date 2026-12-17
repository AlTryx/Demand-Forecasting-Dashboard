import datetime
from decimal import Decimal

from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.businesses.models import Business
from apps.forecasting.models import ForecastResult
from apps.products.models import Product
from apps.sales.models import DailySales
from apps.sales.tests import make_user
from apps.users.models import BusinessUser, User
from .evaluation import evaluate_finished_forecasts, score
from .models import EvaluationMetric

WEEK1 = datetime.date(2026, 11, 2)
WEEK2 = WEEK1 + datetime.timedelta(weeks=1)
WEEK3 = WEEK2 + datetime.timedelta(weeks=1)


class ScoreTests(SimpleTestCase):
    def test_close_enough_is_accurate(self):
        self.assertEqual(score(110, 100)["status"], EvaluationMetric.ForecastStatus.ACCURATE)

    def test_too_high_is_over_forecasted(self):
        result = score(150, 100)
        self.assertEqual(result["status"], EvaluationMetric.ForecastStatus.OVER_FORECASTED)
        self.assertEqual((result["bias"], result["absolute_error"]), (50, Decimal(50)))

    def test_too_low_is_under_forecasted(self):
        self.assertEqual(score(50, 100)["status"], EvaluationMetric.ForecastStatus.UNDER_FORECASTED)

    def test_one_unit_off_on_a_small_number_is_still_accurate(self):
        self.assertEqual(score(3, 2)["status"], EvaluationMetric.ForecastStatus.ACCURATE)

    def test_nothing_sold_has_no_percentage_error(self):
        self.assertIsNone(score(10, 0)["percentage_error"])

    def test_huge_errors_fit_the_fields(self):
        field = EvaluationMetric._meta.get_field("absolute_error")
        self.assertGreaterEqual(field.max_digits - field.decimal_places, 9)


class AccuracyTestCase(TestCase):
    def setUp(self):
        self.business = Business.objects.create(name="Shop")
        self.mug = self.product("Mug")
        self.tea = self.product("Tea")

    def product(self, name, business=None):
        return Product.objects.create(
            name=name, category="Food", price=1, current_stock=0, business=business or self.business
        )

    def forecast(self, product, week, predicted):
        return ForecastResult.objects.create(
            product=product,
            week_start=week,
            predicted_quantity=predicted,
            horizon=ForecastResult.HorizonOptions.ONE_WEEK,
            confidence_score=0.5,
        )

    def sell_week(self, product, week, per_day, days=7):
        DailySales.objects.bulk_create(
            DailySales(business=product.business, product=product, date=week + datetime.timedelta(days=d), units=per_day, revenue=per_day)
            for d in range(days)
        )


class EvaluateFinishedForecastsTests(AccuracyTestCase):
    def test_a_finished_week_is_scored_against_what_was_sold(self):
        forecast = self.forecast(self.mug, WEEK1, 60)
        self.sell_week(self.mug, WEEK1, 10)

        created = evaluate_finished_forecasts(self.business)

        self.assertEqual(created, 1)
        metric = forecast.evaluation
        self.assertEqual((metric.actual_quantity_sold, metric.bias, metric.absolute_error), (70, -10, Decimal("10.00")))

    def test_a_week_that_is_not_over_yet_is_not_scored(self):
        self.forecast(self.mug, WEEK1, 60)
        self.sell_week(self.mug, WEEK1, 10, days=6)

        self.assertEqual(evaluate_finished_forecasts(self.business), 0)
        self.assertFalse(EvaluationMetric.objects.exists())

    def test_running_twice_never_scores_a_forecast_twice(self):
        self.forecast(self.mug, WEEK1, 60)
        self.sell_week(self.mug, WEEK1, 10)

        evaluate_finished_forecasts(self.business)
        self.assertEqual(evaluate_finished_forecasts(self.business), 0)
        self.assertEqual(EvaluationMetric.objects.count(), 1)

    def test_a_product_with_no_sales_that_week_counts_as_zero(self):
        self.forecast(self.tea, WEEK1, 5)
        self.sell_week(self.mug, WEEK1, 10)

        evaluate_finished_forecasts(self.business)

        metric = EvaluationMetric.objects.get()
        self.assertEqual((metric.actual_quantity_sold, metric.bias, metric.percentage_error), (0, 5, None))

    def test_large_errors_are_saved_without_overflowing(self):
        self.forecast(self.mug, WEEK1, 2_000_000)
        self.sell_week(self.mug, WEEK1, 1)

        evaluate_finished_forecasts(self.business)

        self.assertEqual(EvaluationMetric.objects.get().absolute_error, Decimal("1999993.00"))

    def test_other_businesses_sales_do_not_count(self):
        other = Business.objects.create(name="Other")
        stranger = self.product("Mug", business=other)
        self.forecast(self.mug, WEEK1, 70)
        self.sell_week(stranger, WEEK1, 50)
        self.sell_week(self.mug, WEEK1, 10)

        evaluate_finished_forecasts(self.business)

        self.assertEqual(EvaluationMetric.objects.get().actual_quantity_sold, 70)


class AccuracyEndpointTests(AccuracyTestCase):
    def setUp(self):
        super().setUp()
        self.client = APIClient()
        self.client.force_authenticate(make_user("owner", self.business))
        self.forecast(self.mug, WEEK1, 70)
        self.forecast(self.mug, WEEK2, 140)
        self.forecast(self.tea, WEEK1, 20)
        self.sell_week(self.mug, WEEK1, 10)
        self.sell_week(self.mug, WEEK2, 10)
        self.sell_week(self.tea, WEEK1, 10)
        self.sell_week(self.tea, WEEK3, 1)
        evaluate_finished_forecasts(self.business)

    def get(self, **params):
        response = self.client.get("/api/analytics/accuracy/", params)
        self.assertEqual(response.status_code, 200, response.content)
        return response.data

    def test_overall_figures(self):
        overall = self.get()["overall"]

        self.assertEqual(overall["evaluated"], 3)
        self.assertEqual(overall["bias"], 0 + 70 - 50)
        self.assertEqual(overall["wape"], round(120 / 210, 4))
        self.assertEqual(overall["accuracy"], round(1 - 120 / 210, 4))
        self.assertEqual(overall["accurate_share"], round(1 / 3, 4))

    def test_weeks_add_up_predicted_and_actual_in_order(self):
        weeks = self.get()["weeks"]

        self.assertEqual(
            [(w["week_start"], w["predicted"], w["actual"]) for w in weeks],
            [(WEEK1, 90, 140), (WEEK2, 140, 70)],
        )

    def test_products_are_listed_worst_first(self):
        products = self.get()["products"]

        self.assertEqual([p["name"] for p in products], ["Tea", "Mug"])
        self.assertEqual(products[0]["wape"], round(50 / 70, 4))

    def test_one_product_has_no_product_list(self):
        data = self.get(product_id=self.mug.id)

        self.assertEqual(data["products"], [])
        self.assertEqual(data["overall"]["evaluated"], 2)

    def test_date_filter_limits_the_forecast_weeks(self):
        data = self.get(date_from=WEEK2.isoformat())

        self.assertEqual(data["overall"]["evaluated"], 1)
        self.assertEqual([w["week_start"] for w in data["weeks"]], [WEEK2])

    def test_a_bad_date_range_is_rejected(self):
        response = self.client.get("/api/analytics/accuracy/", {"date_from": WEEK2.isoformat(), "date_to": WEEK1.isoformat()})
        self.assertEqual(response.status_code, 400)

    def test_nothing_evaluated_gives_empty_figures(self):
        EvaluationMetric.objects.all().delete()

        data = self.get()
        self.assertEqual((data["overall"]["evaluated"], data["overall"]["accuracy"], data["weeks"], data["products"]), (0, None, [], []))

    def test_every_role_can_read_it(self):
        employee = User.objects.create_user(
            username="emp", email="emp@example.com", password="pass12345!", first_name="E", last_name="M", active_business=self.business
        )
        BusinessUser.objects.create(user=employee, business=self.business, role=BusinessUser.Roles.EMPLOYEE)
        client = APIClient()
        client.force_authenticate(employee)

        self.assertEqual(client.get("/api/analytics/accuracy/").status_code, 200)
