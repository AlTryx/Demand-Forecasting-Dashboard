from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from core.tenancy import BusinessScopedMixin
from .models import Inventory
from .serializers import InventoryDashboardSerializer
from .services import InventoryService

class InventoryViewSet(BusinessScopedMixin, viewsets.ReadOnlyModelViewSet):
    inventory_service = InventoryService()
    serializer_class = InventoryDashboardSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Inventory.objects.none()
        return self.inventory_service.get_annotated_inventory_list(business=self.business)

    @extend_schema(
        responses=inline_serializer(
            "InventoryOverview",
            {
                "stockouts_at_risk_count": serializers.IntegerField(),
                "total_capital_required": serializers.DecimalField(max_digits=14, decimal_places=2),
            },
        ),
    )
    @action(detail=False, methods=['get'])
    def overview(self, request):
        return Response(self.inventory_service.get_overview(self.business))

    def retrieve(self, request, pk=None):
        inventory = self.get_object()
        serializer = self.get_serializer(inventory)
        return Response(serializer.data)
