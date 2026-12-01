from django.utils.dateparse import parse_datetime
from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated

from apps.satellites.permissions import StaffWriteOrAuthenticatedReadOnly
from .models import TLEObservation
from .serializers import TLEObservationSerializer


class TLEObservationPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100


class TLEObservationViewSet(viewsets.ModelViewSet):
    serializer_class = TLEObservationSerializer
    permission_classes = [IsAuthenticated, StaffWriteOrAuthenticatedReadOnly]
    http_method_names = ["get", "post", "head", "options"]
    pagination_class = TLEObservationPagination

    def get_queryset(self):
        queryset = TLEObservation.objects.select_related("satellite")
        satellite_id = self.request.query_params.get("satellite")
        if satellite_id:
            if not satellite_id.isdigit() or int(satellite_id) < 1:
                raise ValidationError({"satellite": "Must be a positive satellite record ID."})
            queryset = queryset.filter(satellite_id=int(satellite_id))

        for parameter, lookup in (("epoch_after", "epoch__gte"), ("epoch_before", "epoch__lte")):
            value = self.request.query_params.get(parameter)
            if value:
                epoch = parse_datetime(value)
                if epoch is None or epoch.utcoffset() is None:
                    raise ValidationError({parameter: "Provide an ISO 8601 datetime with a timezone."})
                queryset = queryset.filter(**{lookup: epoch})
        return queryset
