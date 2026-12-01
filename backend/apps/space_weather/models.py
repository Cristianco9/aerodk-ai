from django.conf import settings
from django.db import models


class DailySpaceWeather(models.Model):
    """Daily solar radio flux and geomagnetic activity with source provenance."""

    observation_date = models.DateField()
    f107_sfu = models.DecimalField(max_digits=7, decimal_places=2)
    ap_index = models.DecimalField(max_digits=5, decimal_places=1)
    source = models.CharField(max_length=64, default="NOAA SWPC")
    source_reference = models.URLField(max_length=500, blank=True)
    imported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="imported_space_weather_records",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-observation_date",)
        constraints = [
            models.UniqueConstraint(
                fields=("observation_date", "source"),
                name="unique_space_weather_date_source",
            ),
            models.CheckConstraint(condition=models.Q(f107_sfu__gt=0), name="space_weather_f107_positive"),
            models.CheckConstraint(
                condition=models.Q(ap_index__gte=0, ap_index__lte=400),
                name="space_weather_ap_range",
            ),
        ]
        indexes = [models.Index(fields=("observation_date",), name="space_weather_date_idx")]

    def __str__(self):
        return f"Space weather {self.observation_date} ({self.source})"
