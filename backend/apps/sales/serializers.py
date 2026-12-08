from rest_framework import serializers

from .models import ImportJob, Order

class OrderItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)

class CheckoutSerializer(serializers.Serializer):
    payment_method = serializers.ChoiceField(choices=Order.PaymentMethods.choices)
    items = OrderItemSerializer(many=True, allow_empty=False)


class ImportJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportJob
        fields = [
            "id",
            "status",
            "file_name",
            "rows_processed",
            "rows_written",
            "rows_skipped",
            "products_created",
            "row_errors",
            "source_currency",
            "exchange_rate",
            "exchange_rate_date",
            "error",
            "created_at",
            "finished_at",
        ]
        read_only_fields = fields
