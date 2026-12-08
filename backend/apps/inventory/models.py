from django.db import models
from core.models import TimeStampedModel

class Inventory(TimeStampedModel):
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE)
    days_of_stock_left = models.IntegerField(null=True, blank=True)
    recommended_reorder_quantity = models.IntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['product'], name='inventory_one_per_product'),
        ]
