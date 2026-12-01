from django.contrib import admin

from .models import TrainingJob


@admin.register(TrainingJob)
class TrainingJobAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "dataset", "feature_set", "status", "created_at")
    list_filter = ("status", "feature_set", "created_at")
    search_fields = ("name", "owner__username", "public_id")
    readonly_fields = (
        "public_id", "owner", "dataset", "configuration", "status", "task_id",
        "error_message", "created_at", "started_at", "finished_at", "model_version",
    )
