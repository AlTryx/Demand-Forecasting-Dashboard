from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db.models import Max, Sum
from django.db.models.functions import TruncWeek

from apps.forecasting.models import ForecastResult
from apps.sales.models import DailySales
from .models import EvaluationMetric

LAST_DAY_OF_WEEK = timedelta(days=6)
WEEK = timedelta(days=7)


def score(predicted, actual):
    error = predicted - actual
    allowed = max(1, settings.FORECAST_ACCURATE_TOLERANCE * actual)
    if abs(error) <= allowed:
        status = EvaluationMetric.ForecastStatus.ACCURATE
    elif error > 0:
        status = EvaluationMetric.ForecastStatus.OVER_FORECASTED
    else:
        status = EvaluationMetric.ForecastStatus.UNDER_FORECASTED
    percentage = Decimal(abs(error)) * 100 / actual if actual else None
    return {
        "actual_quantity_sold": actual,
        "absolute_error": Decimal(abs(error)),
        "percentage_error": percentage.quantize(Decimal("0.01")) if percentage is not None else None,
        "bias": error,
        "status": status,
    }


def evaluate_finished_forecasts(business):
    latest = DailySales.objects.filter(business=business).aggregate(latest=Max("date"))["latest"]
    if latest is None:
        return 0

    pending = list(
        ForecastResult.objects.filter(
            product__business=business,
            week_start__isnull=False,
            week_start__lte=latest - LAST_DAY_OF_WEEK,
            evaluation__isnull=True,
        )
    )
    if not pending:
        return 0

    first = min(f.week_start for f in pending)
    last = max(f.week_start for f in pending)
    actuals = {
        (row["product_id"], row["week"]): row["units"]
        for row in DailySales.objects.filter(
            business=business,
            product_id__in={f.product_id for f in pending},
            date__gte=first,
            date__lt=last + WEEK,
        )
        .annotate(week=TruncWeek("date"))
        .values("product_id", "week")
        .annotate(units=Sum("units"))
    }

    metrics = [
        EvaluationMetric(
            forecast_result=forecast,
            **score(forecast.predicted_quantity, actuals.get((forecast.product_id, forecast.week_start), 0)),
        )
        for forecast in pending
    ]
    EvaluationMetric.objects.bulk_create(metrics, ignore_conflicts=True)
    return len(metrics)
