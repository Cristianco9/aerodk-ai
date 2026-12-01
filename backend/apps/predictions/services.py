"""Transactional lifecycle operations for registered model versions."""

from django.db import transaction

from .models import ModelVersion


@transaction.atomic
def activate_model_version(model_version: ModelVersion) -> ModelVersion:
    """Activate one model for its owner/name/horizon and deactivate its peers."""
    versions = ModelVersion.objects.select_for_update().filter(
        owner_id=model_version.owner_id,
        name=model_version.name,
        horizon_hours=model_version.horizon_hours,
    )
    versions.exclude(pk=model_version.pk).filter(is_active=True).update(is_active=False)
    model_version.is_active = True
    model_version.save(update_fields=("is_active",))
    return model_version


@transaction.atomic
def deactivate_model_version(model_version: ModelVersion) -> ModelVersion:
    model_version.is_active = False
    model_version.save(update_fields=("is_active",))
    return model_version
