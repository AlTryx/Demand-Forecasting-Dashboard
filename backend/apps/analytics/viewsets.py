from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from core.tenancy import BusinessScopedMixin
from .accuracy import AccuracyService
from .schemas import AccuracySerializer, SalesSummarySerializer, SalesTimelineSerializer, TopProductsSerializer
from .services import AnalyticsService

DEFAULT_TIMELINE_WEEKS = 12


class AnalyticsParams(serializers.Serializer):
    product_id = serializers.IntegerField(required=False, min_value=1)
    weeks = serializers.IntegerField(required=False, min_value=1, max_value=104)
    limit = serializers.IntegerField(required=False, min_value=1, max_value=50, default=5)
    order_by = serializers.ChoiceField(choices=["units", "revenue"], required=False, default="revenue")


class AccuracyParams(serializers.Serializer):
    product_id = serializers.IntegerField(required=False, min_value=1)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    limit = serializers.IntegerField(required=False, min_value=1, max_value=200, default=50)

    def validate(self, attrs):
        if attrs.get("date_from") and attrs.get("date_to") and attrs["date_from"] > attrs["date_to"]:
            raise serializers.ValidationError({"date_from": "Must be on or before date_to."})
        return attrs


class AnalyticsView(BusinessScopedMixin, APIView):
    def service_and_params(self, request, use_product=True):
        params = AnalyticsParams(data=request.query_params)
        params.is_valid(raise_exception=True)
        data = params.validated_data
        product_id = data.get("product_id") if use_product else None
        return AnalyticsService(self.business, product_id), data


class SummaryView(AnalyticsView):
    @extend_schema(
        parameters=[OpenApiParameter("product_id", int, description="Only this product")],
        responses=SalesSummarySerializer,
    )
    def get(self, request):
        service, _ = self.service_and_params(request)
        return Response(service.summary())


class TimelineView(AnalyticsView):
    @extend_schema(
        parameters=[
            OpenApiParameter("product_id", int, description="Only this product"),
            OpenApiParameter("weeks", int, description="Weeks of history, 1 to 104 (default 12)"),
        ],
        responses=SalesTimelineSerializer,
    )
    def get(self, request):
        service, params = self.service_and_params(request)
        return Response(service.timeline(params.get("weeks", DEFAULT_TIMELINE_WEEKS)))


class TopProductsView(AnalyticsView):
    @extend_schema(
        parameters=[
            OpenApiParameter("limit", int, description="1 to 50 (default 5)"),
            OpenApiParameter("weeks", int, description="Only the last N complete weeks"),
            OpenApiParameter("order_by", str, enum=["units", "revenue"], description="Default revenue"),
        ],
        responses=TopProductsSerializer,
    )
    def get(self, request):
        service, params = self.service_and_params(request, use_product=False)
        return Response(service.top_products(params["limit"], params.get("weeks"), params["order_by"]))


class AccuracyView(AnalyticsView):
    @extend_schema(
        parameters=[
            OpenApiParameter("product_id", int, description="Only this product"),
            OpenApiParameter("date_from", str, description="First forecast week, ISO date"),
            OpenApiParameter("date_to", str, description="Last forecast week, ISO date"),
            OpenApiParameter("limit", int, description="Products listed, 1 to 200 (default 50), worst first"),
        ],
        responses=AccuracySerializer,
        description="How close finished forecasts were to what was actually sold.",
    )
    def get(self, request):
        params = AccuracyParams(data=request.query_params)
        params.is_valid(raise_exception=True)
        data = params.validated_data
        service = AccuracyService(self.business, data.get("product_id"), data.get("date_from"), data.get("date_to"))
        return Response(service.result(data["limit"]))
