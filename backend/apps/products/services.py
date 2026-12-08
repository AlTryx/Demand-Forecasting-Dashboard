from django.db import transaction
from django.db.models import Q

from .models import Product, StockLog
from rest_framework.exceptions import NotFound, ValidationError

class ProductService:
    @staticmethod
    def validate_adjustment_reason(reason):
        if reason not in StockLog.ChangeReasons.values:
            valid_reasons = ", ".join(StockLog.ChangeReasons.values)
            raise ValidationError(f"Reason must be one of: {valid_reasons}")

    @staticmethod
    def create_product(name, category, price, current_stock, business, stock_keeping_unit=None):
        return Product.objects.create(
            name=name,
            category=category,
            price=price,
            current_stock=current_stock,
            business=business,
            stock_keeping_unit=stock_keeping_unit,
        )

    @staticmethod
    def create_stock_log(product, quantity_changed, reason):
        return StockLog.objects.create(
            product=product,
            quantity_changed=quantity_changed,
            reason=reason
        )

    def get_product(self, product_id, business, for_update=False):
        products = Product.objects.select_for_update() if for_update else Product.objects
        try:
            return products.get(id=product_id, business=business)
        except Product.DoesNotExist:
            raise NotFound("Product does not exist.")

    def get_all_products(self, business):
        return Product.objects.filter(business=business).order_by("created_at").select_related('business')

    def get_all_active_products_for_system(self):
        return Product.objects.all()

    @transaction.atomic
    def update_product(self, product_id, business, **kwargs):
        product = self.get_product(product_id, business, for_update=True)

        for field, value in kwargs.items():
            if hasattr(product, field):
                setattr(product, field, value)

        product.save()
        return product

    def delete_product(self, product_id, business):
        product = self.get_product(product_id, business)
        product.delete()

    def get_products_by_category(self, business, category):
        return Product.objects.filter(business=business, category=category)

    def get_products_by_business(self, business):
        return Product.objects.filter(business=business)

    def search_products_by_name(self, business, query):
        return (
            Product.objects.filter(business=business)
            .filter(Q(name__icontains=query) | Q(stock_keeping_unit__icontains=query))
            .order_by("name")
        )

    def get_low_stock_products(self, business, threshold):
        return Product.objects.filter(
            business=business,
            current_stock__lte=threshold
        )

    def get_out_of_stock_products(self, business):
        return Product.objects.filter(
            business=business,
            current_stock=0
        )

    @transaction.atomic
    def adjust_stock(self, product_id, business, amount, reason):
        if amount <= 0:
            raise ValidationError("Amount must be positive")

        self.validate_adjustment_reason(reason)

        product = self.get_product(product_id, business, for_update=True)
        new_stock = product.current_stock + amount

        if new_stock < 0:
            raise ValidationError("Not enough stock")

        product.current_stock = new_stock
        product.save()

        self.create_stock_log(product, amount, reason)
        return product

    @transaction.atomic
    def decrease_stock(self, product_id, business, amount, reason=StockLog.ChangeReasons.SALE):
        self.validate_adjustment_reason(reason)
        if amount <= 0:
            raise ValidationError("Amount must be positive")

        product = self.get_product(product_id, business, for_update=True)

        if product.current_stock < amount:
            raise ValidationError("Not enough stock")

        product.current_stock -= amount
        product.save()

        self.create_stock_log(product, -amount, reason)
        return product

    @transaction.atomic
    def increase_stock(self, product_id, business, amount, reason=StockLog.ChangeReasons.RESTOCK):
        self.validate_adjustment_reason(reason)
        if amount <= 0:
            raise ValidationError("Amount must be positive")

        product = self.get_product(product_id, business, for_update=True)

        product.current_stock += amount
        product.save()

        self.create_stock_log(product, amount, reason)
        return product