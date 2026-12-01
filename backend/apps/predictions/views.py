from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import ModelVersion
from .serializers import ModelVersionSerializer


class ModelVersionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ModelVersionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = ModelVersion.objects.select_related("dataset", "owner")
        if self.request.user.is_staff:
            return queryset
        return queryset.filter(owner=self.request.user)

    @action(detail=True, methods=["get"])
    def metrics(self, request, *args, **kwargs):
        model = self.get_object()
        return Response({
            "training": model.training_metrics,
            "validation": model.validation_metrics,
            "test": model.test_metrics,
        })
