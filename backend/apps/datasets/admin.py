from django.contrib import admin

from .models import Dataset


@admin.register(Dataset)
class DatasetAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "row_count", "horizon_hours", "status", "created_at")
    list_filter = ("status", "horizon_hours", "created_at")
    search_fields = ("name", "owner__username", "sha256")
    readonly_fields = (
        "public_id", "original_filename", "file_size_bytes", "sha256", "row_count",
        "horizon_hours", "status", "created_at",
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("owner")
