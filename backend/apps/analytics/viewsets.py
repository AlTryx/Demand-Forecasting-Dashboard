from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from core.tenancy import BusinessScopedMixin
from .schemas import SalesSummarySerializer, SalesTimelineSerializer, TopProductsSerializer
from .services import AnalyticsService

DEFAULT_TIMELINE_WEEKS = 12


class AnalyticsParams(serializers.Serializer):
    product_id = serializers.IntegerField(required=False, min_value=1)
    weeks = serializers.IntegerField(required=False, min_value=1, max_value=104)
    limit = serializers.IntegerField(required=False, min_value=1, max_value=50, default=5)
    order_by = serializers.ChoiceField(choices=["units", "revenue"], required=False, default="revenue")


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
