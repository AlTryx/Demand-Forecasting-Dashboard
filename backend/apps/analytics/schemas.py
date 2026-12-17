from rest_framework import serializers


class SalesSummarySerializer(serializers.Serializer):
    has_data = serializers.BooleanField()
    product_count = serializers.IntegerField()
    total_units = serializers.IntegerField()
    total_revenue = serializers.FloatField()
    date_from = serializers.DateField(allow_null=True)
    date_to = serializers.DateField(allow_null=True)
    last_week_units = serializers.IntegerField()
    previous_week_units = serializers.IntegerField()
    avg_unit_price = serializers.FloatField(allow_null=True)


class TimelineWeekSerializer(serializers.Serializer):
    week_start = serializers.DateField()
    units = serializers.IntegerField()
    revenue = serializers.FloatField()


class ForecastPointSerializer(serializers.Serializer):
    week_start = serializers.DateField()
    predicted = serializers.IntegerField()
    lower = serializers.IntegerField(allow_null=True)
    upper = serializers.IntegerField(allow_null=True)
    confidence = serializers.FloatField()


class SalesTimelineSerializer(serializers.Serializer):
    weeks = TimelineWeekSerializer(many=True)
    forecast = ForecastPointSerializer(allow_null=True)


class TopProductSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    sku = serializers.CharField(allow_null=True)
    units = serializers.IntegerField()
    revenue = serializers.FloatField()


class OtherProductsSerializer(serializers.Serializer):
    units = serializers.IntegerField()
    revenue = serializers.FloatField()
    product_count = serializers.IntegerField()


class TopProductsSerializer(serializers.Serializer):
    items = TopProductSerializer(many=True)
    other = OtherProductsSerializer()
    total_units = serializers.IntegerField()
    total_revenue = serializers.FloatField()
