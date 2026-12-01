from django.contrib import admin

from .models import ModelVersion, PredictionRecord
from .services import activate_model_version, deactivate_model_version


@admin.register(ModelVersion)
class ModelVersionAdmin(admin.ModelAdmin):
    list_display = ("name", "version", "owner", "horizon_hours", "feature_set", "is_active", "created_at")
    list_filter = ("horizon_hours", "feature_set", "is_active", "created_at")
    search_fields = ("name", "owner__username", "dataset_fingerprint")
    readonly_fields = ("public_id", "artifact_sha256", "created_at", "is_active")
    raw_id_fields = ("owner", "dataset")
    actions = ("activate_selected", "deactivate_selected")

    @admin.action(description="Activate selected model version (replaces active peer)")
    def activate_selected(self, request, queryset):
        for version in queryset:
            activate_model_version(version)

    @admin.action(description="Deactivate selected model versions")
    def deactivate_selected(self, request, queryset):
        for version in queryset:
            deactivate_model_version(version)

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("owner", "dataset")


@admin.register(PredictionRecord)
class PredictionRecordAdmin(admin.ModelAdmin):
    list_display = ("public_id", "owner", "model_version", "predicted_delta_a_km", "horizon_hours", "created_at")
    list_filter = ("horizon_hours", "created_at")
    search_fields = ("public_id", "owner__username", "model_version__name")
    readonly_fields = tuple(field.name for field in PredictionRecord._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
