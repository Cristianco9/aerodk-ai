from django.contrib import admin

from .models import TLEObservation


@admin.register(TLEObservation)
class TLEObservationAdmin(admin.ModelAdmin):
    list_display = ("satellite", "epoch", "source", "mean_motion_rev_per_day", "approximate_altitude_km")
    list_filter = ("source",)
    search_fields = ("satellite__name", "satellite__norad_catalog_id")
    readonly_fields = (
        "epoch", "inclination_deg", "raan_deg", "eccentricity", "argument_of_perigee_deg",
        "mean_anomaly_deg", "mean_motion_rev_per_day", "bstar", "semi_major_axis_km",
        "approximate_altitude_km", "created_at",
    )
