import uuid
from pathlib import Path

from django.conf import settings
from django.db import transaction
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import mixins, serializers, viewsets, status
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser
from rest_framework.exceptions import ValidationError

from core.tenancy import BusinessScopedMixin
from .imports import ACTIVE_STATUSES, expire_stale_jobs, start_import_in_background
from .models import ImportJob
from .serializers import CheckoutSerializer, ImportJobSerializer
from .services import SalesService

class SalesViewSet(BusinessScopedMixin, viewsets.ViewSet):
    @extend_schema(
        request=CheckoutSerializer,
        responses={
            201: inline_serializer("CheckoutResult", {"status": serializers.CharField(), "order_id": serializers.IntegerField()}),
            400: None,
        },
    )
    def create(self, request):
        serializer = CheckoutSerializer(data=request.data)
        if serializer.is_valid():
            sales_service = SalesService()
            business = self.business

            order = sales_service.process_checkout(
                business=business,
                items_data=serializer.validated_data['items'],
                payment_method=serializer.validated_data['payment_method']
            )
            return Response(
                {"status": "Success", "order_id": order.id},
                status=status.HTTP_201_CREATED
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SalesImportViewSet(BusinessScopedMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = ImportJobSerializer
    manager_actions = frozenset({"create"})
    parser_classes = [MultiPartParser]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return ImportJob.objects.none()
        return ImportJob.objects.filter(business=self.business)

    @extend_schema(
        request={"multipart/form-data": inline_serializer("SalesImportUpload", {"file": serializers.FileField()})},
        responses={202: ImportJobSerializer, 400: None, 409: None},
        description="Upload a CSV with the columns date, product, units, revenue. Revenue is read as EUR. Owner or manager only.",
    )
    def create(self, request):
        business = self.business
        upload = request.FILES.get("file")

        if upload is None:
            raise ValidationError({"file": ["No file was uploaded."]})
        if not upload.name.lower().endswith(".csv"):
            raise ValidationError({"file": ["Only .csv files are supported."]})
        if upload.size > settings.SALES_IMPORT_MAX_BYTES:
            limit_mb = settings.SALES_IMPORT_MAX_BYTES // (1024 * 1024)
            raise ValidationError({"file": [f"The file is larger than {limit_mb} MB."]})

        expire_stale_jobs(business)
        if ImportJob.objects.filter(business=business, status__in=ACTIVE_STATUSES).exists():
            return Response(
                {"detail": "Another import is still running. Wait for it to finish."},
                status=status.HTTP_409_CONFLICT,
            )

        import_dir = Path(settings.SALES_IMPORT_DIR)
        import_dir.mkdir(parents=True, exist_ok=True)
        path = import_dir / f"{uuid.uuid4()}.csv"
        with path.open("wb") as destination:
            for part in upload.chunks():
                destination.write(part)

        job = ImportJob.objects.create(
            business=business,
            created_by=request.user,
            file_name=Path(upload.name).name[:255],
            file_path=str(path),
        )
        transaction.on_commit(lambda: start_import_in_background(job.id))
        return Response(ImportJobSerializer(job).data, status=status.HTTP_202_ACCEPTED)
