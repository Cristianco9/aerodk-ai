from rest_framework import viewsets
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import ScopedRateThrottle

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

    def get_queryset(self):
        # Uploaded scientific data is private to its owner, including for detail URLs.
        return Dataset.objects.filter(owner=self.request.user)
