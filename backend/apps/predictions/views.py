from django.db import transaction

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.audit.services import record_event
from .inference import ModelArtifactError, predict_delta_a
from .models import ModelVersion, PredictionRecord
from .serializers import ModelVersionSerializer, PredictionRecordSerializer, PredictionRequestSerializer


class ModelUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "The selected model is currently unavailable for inference."
    default_code = "model_unavailable"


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


class PredictionViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "predictions"
    lookup_field = "public_id"
    lookup_url_kwarg = "public_id"

    def get_queryset(self):
        return PredictionRecord.objects.filter(owner=self.request.user).select_related("model_version")

    def get_serializer_class(self):
        return PredictionRequestSerializer if self.action == "create" else PredictionRecordSerializer

    def list(self, request):
        return Response(PredictionRecordSerializer(self.get_queryset(), many=True).data)

    def retrieve(self, request, public_id=None):
        return Response(PredictionRecordSerializer(self.get_object()).data)

    @transaction.atomic
    def create(self, request):
        serializer = PredictionRequestSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        model_version = serializer.validated_data["model_version"]
        features = serializer.validated_data["features"]
        try:
            estimate = predict_delta_a(model_version, features)
        except ModelArtifactError as exc:
            raise ModelUnavailable() from exc
        prediction = PredictionRecord.objects.create(
            owner=request.user,
            model_version=model_version,
            input_features=features,
            predicted_delta_a_km=estimate,
            horizon_hours=model_version.horizon_hours,
        )
        record_event(
            actor=request.user,
            event_type="prediction.created",
            target=prediction,
            metadata={"model_version_id": str(model_version.public_id), "horizon_hours": model_version.horizon_hours},
        )
        return Response(PredictionRecordSerializer(prediction).data, status=status.HTTP_201_CREATED)
