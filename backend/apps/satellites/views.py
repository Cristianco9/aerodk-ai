from django.db.models import Q
from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated

from .models import Satellite
from .permissions import StaffWriteOrAuthenticatedReadOnly
from .serializers import SatelliteSerializer


class SatellitePagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100


class SatelliteViewSet(viewsets.ModelViewSet):
    serializer_class = SatelliteSerializer
    permission_classes = [IsAuthenticated, StaffWriteOrAuthenticatedReadOnly]
    pagination_class = SatellitePagination
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self):
        queryset = Satellite.objects.all()

        norad_id = self.request.query_params.get("norad_catalog_id")
        if norad_id is not None:
            try:
                norad_id = int(norad_id)
            except ValueError as exc:
                raise ValidationError({"norad_catalog_id": "Must be an integer."}) from exc
            if norad_id < 1:
                raise ValidationError({"norad_catalog_id": "Must be a positive integer."})
            queryset = queryset.filter(norad_catalog_id=norad_id)

        object_type = self.request.query_params.get("object_type")
        if object_type is not None:
            allowed_types = Satellite.ObjectType.values
            if object_type not in allowed_types:
                raise ValidationError({"object_type": f"Choose one of: {', '.join(allowed_types)}."})
            queryset = queryset.filter(object_type=object_type)

        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            if is_active.lower() not in {"true", "false"}:
                raise ValidationError({"is_active": "Must be 'true' or 'false'."})
            queryset = queryset.filter(is_active=is_active.lower() == "true")

        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(international_designator__icontains=search)
            )

        ordering = self.request.query_params.get("ordering")
        allowed_ordering = {"name", "norad_catalog_id", "launch_date", "-name", "-norad_catalog_id", "-launch_date"}
        if ordering is not None:
            if ordering not in allowed_ordering:
                raise ValidationError({"ordering": "Unsupported ordering field."})
            queryset = queryset.order_by(ordering, "norad_catalog_id")

        return queryset
