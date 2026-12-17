from django.db.models import Count, F, Sum
from rest_framework.exceptions import NotFound

from apps.products.models import Product
from .models import EvaluationMetric

MAX_WEEKS = 104


def accuracy_figures(count, actual, absolute_error, bias, accurate):
    wape = absolute_error / actual if actual else None
    return {
        "evaluated": count,
        "wape": round(wape, 4) if wape is not None else None,
        "accuracy": round(max(0.0, 1 - wape), 4) if wape is not None else None,
        "bias": bias,
        "accurate_share": round(accurate / count, 4) if count else None,
    }


class AccuracyService:
    def __init__(self, business, product_id=None, date_from=None, date_to=None):
        if product_id is not None and not Product.objects.filter(id=product_id, business=business).exists():
            raise NotFound("Product not found.")
        qs = EvaluationMetric.objects.filter(forecast_result__product__business=business)
        if product_id is not None:
            qs = qs.filter(forecast_result__product_id=product_id)
        if date_from is not None:
            qs = qs.filter(forecast_result__week_start__gte=date_from)
        if date_to is not None:
            qs = qs.filter(forecast_result__week_start__lte=date_to)
        self.qs = qs
        self.product_id = product_id

    def overall(self):
        totals = self.qs.aggregate(
            count=Count("id"),
            actual=Sum("actual_quantity_sold"),
            error=Sum("absolute_error"),
            bias=Sum("bias"),
        )
        accurate = self.qs.filter(status=EvaluationMetric.ForecastStatus.ACCURATE).count()
        return accuracy_figures(
            totals["count"],
            totals["actual"] or 0,
            float(totals["error"] or 0),
            totals["bias"] or 0,
            accurate,
        )

    def weeks(self):
        rows = (
            self.qs.values(week_start=F("forecast_result__week_start"))
            .annotate(predicted=Sum("forecast_result__predicted_quantity"), actual=Sum("actual_quantity_sold"))
            .order_by("-week_start")[:MAX_WEEKS]
        )
        return sorted(rows, key=lambda row: row["week_start"])

    def products(self, limit):
        rows = (
            self.qs.values(
                product_id=F("forecast_result__product_id"),
                name=F("forecast_result__product__name"),
                sku=F("forecast_result__product__stock_keeping_unit"),
            )
            .annotate(
                evaluated=Count("id"),
                actual=Sum("actual_quantity_sold"),
                error=Sum("absolute_error"),
                bias_total=Sum("bias"),
            )
        )
        accurate = dict(
            self.qs.filter(status=EvaluationMetric.ForecastStatus.ACCURATE)
            .values_list("forecast_result__product_id")
            .annotate(n=Count("id"))
        )
        items = []
        for row in rows:
            figures = accuracy_figures(
                row["evaluated"], row["actual"] or 0, float(row["error"] or 0), row["bias_total"] or 0,
                accurate.get(row["product_id"], 0),
            )
            items.append({"id": row["product_id"], "name": row["name"], "sku": row["sku"], **figures})
        items.sort(key=lambda item: (item["wape"] is None, -(item["wape"] or 0), item["id"]))
        return items[:limit]

    def result(self, limit):
        return {
            "overall": self.overall(),
            "weeks": self.weeks(),
            "products": [] if self.product_id is not None else self.products(limit),
        }
