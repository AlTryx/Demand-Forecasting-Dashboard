from django.conf import settings
from django.db import transaction
from django.db.models import (
    Case, CharField, Count, DecimalField, F, IntegerField, OuterRef, Q, Subquery, Sum, Value, When,
)
from django.db.models.functions import Greatest

from apps.forecasting.models import ForecastResult
from apps.products.models import Product
from .models import Inventory

FORECAST_DAYS = ForecastResult.HorizonOptions.ONE_WEEK


class Status:
    UNKNOWN = "UNKNOWN"
    STOCKOUT_RISK = "STOCKOUT_RISK"
    OVERSTOCK = "OVERSTOCK"
    OK = "OK"


def latest_demand(product_ref):
    return Subquery(
        ForecastResult.objects.filter(product_id=OuterRef(product_ref), horizon=FORECAST_DAYS)
        .order_by(F("week_start").desc(nulls_last=True), "-generated_at", "-id")
        .values("predicted_quantity")[:1]
    )


def days_of_stock(stock, weekly_demand):
    if not weekly_demand:
        return None
    return stock * FORECAST_DAYS // weekly_demand


class InventoryService:
    @staticmethod
    @transaction.atomic
    def refresh(product_ids):
        products = (
            Product.objects.filter(id__in=product_ids)
            .annotate(demand=latest_demand("pk"))
            .filter(demand__isnull=False)
        )
        rows = [
            Inventory(
                product=product,
                days_of_stock_left=days_of_stock(product.current_stock, product.demand),
                recommended_reorder_quantity=max(0, product.demand - product.current_stock),
            )
            for product in products
        ]
        Inventory.objects.bulk_create(
            rows,
            batch_size=1_000,
            update_conflicts=True,
            unique_fields=["product"],
            update_fields=["days_of_stock_left", "recommended_reorder_quantity", "updated_at"],
        )
        return len(rows)

    @staticmethod
    def get_annotated_inventory_list(business):
        stock = F("product__current_stock")
        return (
            Inventory.objects.filter(product__business=business)
            .annotate(forecasted_demand=latest_demand("product_id"))
            .annotate(
                computed_days_left=Case(
                    When(forecasted_demand__gt=0, then=stock * FORECAST_DAYS / F("forecasted_demand")),
                    output_field=IntegerField(),
                ),
                computed_reorder_quantity=Case(
                    When(forecasted_demand__isnull=False, then=Greatest(Value(0), F("forecasted_demand") - stock)),
                    default=Value(0),
                    output_field=IntegerField(),
                ),
            )
            .annotate(
                computed_status=Case(
                    When(forecasted_demand__isnull=True, then=Value(Status.UNKNOWN)),
                    When(product__current_stock__lt=F("forecasted_demand"), then=Value(Status.STOCKOUT_RISK)),
                    When(computed_days_left__gt=settings.INVENTORY_OVERSTOCK_DAYS, then=Value(Status.OVERSTOCK)),
                    When(forecasted_demand=0, product__current_stock__gt=0, then=Value(Status.OVERSTOCK)),
                    default=Value(Status.OK),
                    output_field=CharField(),
                )
            )
            .select_related("product")
            .order_by("product__name", "id")
        )

    @classmethod
    def get_overview(cls, business):
        totals = cls.get_annotated_inventory_list(business).aggregate(
            stockouts_at_risk_count=Count("id", filter=Q(computed_status=Status.STOCKOUT_RISK)),
            total_capital_required=Sum(
                F("computed_reorder_quantity") * F("product__price"),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
        )
        totals["total_capital_required"] = totals["total_capital_required"] or 0
        return totals
