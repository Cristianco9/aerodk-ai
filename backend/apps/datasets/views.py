from django.db import transaction

from rest_framework import viewsets
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import ScopedRateThrottle

from apps.audit.services import record_event
from .models import Dataset
from .serializers import DatasetSerializer


class DatasetPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100


class DatasetViewSet(viewsets.ModelViewSet):
    serializer_class = DatasetSerializer
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "datasets"
    pagination_class = DatasetPagination
    http_method_names = ["get", "post", "head", "options"]

    def get_throttles(self):
        # Dataset metadata reads may paginate through a large private catalog;
        # keep the quota on storage-consuming uploads instead.
        if self.action in {"list", "retrieve"}:
            return []
        return super().get_throttles()

    def get_queryset(self):
        # Uploaded scientific data is private to its owner, including for detail URLs.
        return Dataset.objects.filter(owner=self.request.user)

    @transaction.atomic
    def perform_create(self, serializer):
        dataset = serializer.save()
        record_event(
            actor=self.request.user,
            event_type="dataset.uploaded",
            target=dataset,
            metadata={"row_count": dataset.row_count, "horizon_hours": dataset.horizon_hours},
        )
