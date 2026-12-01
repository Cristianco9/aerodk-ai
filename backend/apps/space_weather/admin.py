from django.contrib import admin

from .models import DailySpaceWeather


@admin.register(DailySpaceWeather)
class DailySpaceWeatherAdmin(admin.ModelAdmin):
    list_display = ("observation_date", "f107_sfu", "ap_index", "source")
    list_filter = ("source",)
    search_fields = ("source",)
    date_hierarchy = "observation_date"
    readonly_fields = ("created_at",)
