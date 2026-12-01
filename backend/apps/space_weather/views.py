from django.utils.dateparse import parse_date
from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated

from apps.satellites.permissions import StaffWriteOrAuthenticatedReadOnly
from .models import DailySpaceWeather
from .serializers import DailySpaceWeatherSerializer


class SpaceWeatherPagination(PageNumberPagination):
    page_size = 31
    page_size_query_param = "page_size"
    max_page_size = 100


class DailySpaceWeatherViewSet(viewsets.ModelViewSet):
    serializer_class = DailySpaceWeatherSerializer
    permission_classes = [IsAuthenticated, StaffWriteOrAuthenticatedReadOnly]
    pagination_class = SpaceWeatherPagination
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        queryset = DailySpaceWeather.objects.all()
        for parameter, lookup in (("date_after", "observation_date__gte"), ("date_before", "observation_date__lte")):
            value = self.request.query_params.get(parameter)
            if value:
                date = parse_date(value)
                if date is None:
                    raise ValidationError({parameter: "Provide a date in YYYY-MM-DD format."})
                queryset = queryset.filter(**{lookup: date})
        return queryset
