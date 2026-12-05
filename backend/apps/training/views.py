from django.db import transaction
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.audit.services import record_event
from .models import TrainingJob
from .serializers import TrainingJobCreateSerializer, TrainingJobSerializer
from .services import TrainingQueueError, cancel_training_job, create_training_job


class CanManageTraining(BasePermission):
    """Only researchers and administrators can start or cancel training work."""

    message = "A researcher or administrator role is required for training operations."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (user.is_superuser or user.role in {user.Role.RESEARCHER, user.Role.ADMINISTRATOR})
        )


class TrainingJobViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "training_jobs"
    lookup_field = "public_id"
    lookup_url_kwarg = "public_id"

    def get_throttles(self):
        # Job reads are lightweight status queries; keep the account quota on
        # operations that enqueue or cancel resource-consuming work.
        if self.action in {"list", "retrieve"}:
            return []
        return super().get_throttles()

    def get_permissions(self):
        if self.action in {"create", "cancel"}:
            return [CanManageTraining()]
        return [permission() for permission in self.permission_classes]

    def get_queryset(self):
        return TrainingJob.objects.filter(owner=self.request.user).select_related("dataset", "model_version")

    def get_serializer_class(self):
        return TrainingJobCreateSerializer if self.action == "create" else TrainingJobSerializer

    def list(self, request):
        jobs = self.get_queryset()
        return Response(TrainingJobSerializer(jobs, many=True).data)

    def retrieve(self, request, public_id=None):
        job = self.get_object()
        return Response(TrainingJobSerializer(job).data)

    @transaction.atomic
    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        configuration = {
            **{key: values[key] for key in ("seed", "epochs", "batch_size", "patience", "learning_rate")},
            "optimizer": "Adam",
            "weight_decay": 1e-4,
            "gradient_clip_norm": 1.0,
            "validation_strategy": "chronological_with_horizon_purge",
            "activate_on_success": True,
        }
        try:
            job = create_training_job(
                owner=request.user,
                dataset=values["dataset"],
                name=values["name"],
                feature_set=values["feature_set"],
                configuration=configuration,
            )
        except TrainingQueueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        job.refresh_from_db()
        record_event(
            actor=request.user,
            event_type="training.created",
            target=job,
            metadata={"feature_set": job.feature_set, "dataset_id": job.dataset_id},
        )
        return Response(TrainingJobSerializer(job).data, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def cancel(self, request, public_id=None):
        job = self.get_object()
        try:
            job = cancel_training_job(job)
        except TrainingQueueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        record_event(
            actor=request.user,
            event_type="training.cancelled",
            target=job,
            metadata={"status": job.status},
        )
        return Response(TrainingJobSerializer(job).data)
