from .models import DailySales, Order, OrderLine
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError
from apps.products.services import ProductService

class SalesService:
    def process_checkout(self, business, items_data, payment_method):
        with transaction.atomic():
            order = Order.objects.create(business=business,payment_method=payment_method)
            product_service = ProductService()
            for item in sorted(items_data, key=lambda item: item['product_id']):
                product = product_service.get_product(item['product_id'], business, for_update=True)
                OrderLine.objects.create(
                    order=order,
                    product=product,
                    quantity_sold=item['quantity'],
                    unit_price_at_sale=product.price
                )
                product_service.decrease_stock(
                    product_id=product.id,
                    business=business,
                    amount=item['quantity']
                )
                self._add_to_daily_sales(order, product, item['quantity'])
            return order

    def _add_to_daily_sales(self, order, product, quantity):
        day, _ = DailySales.objects.get_or_create(
            product=product,
            date=timezone.localdate(order.created_at),
            defaults={"business": order.business, "units": 0, "revenue": 0},
        )
        DailySales.objects.filter(pk=day.pk).update(
            units=F("units") + quantity,
            revenue=F("revenue") + product.price * quantity,
        )
