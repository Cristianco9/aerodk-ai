from django.contrib import admin

from .models import Satellite


@admin.register(Satellite)
class SatelliteAdmin(admin.ModelAdmin):
    list_display = ("norad_catalog_id", "name", "object_type", "launch_date", "is_active")
    list_filter = ("object_type", "is_active")
    search_fields = ("name", "international_designator")
