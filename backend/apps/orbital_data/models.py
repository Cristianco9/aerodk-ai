from django.conf import settings
from django.db import models

from apps.satellites.models import Satellite


class TLEObservation(models.Model):
    """One raw TLE snapshot and its derived mean orbital elements."""

    satellite = models.ForeignKey(Satellite, on_delete=models.PROTECT, related_name="tle_observations")
    epoch = models.DateTimeField()
    line1 = models.CharField(max_length=69)
    line2 = models.CharField(max_length=69)
    source = models.CharField(max_length=32, default="manual")
    source_reference = models.URLField(max_length=500, blank=True)
    imported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="imported_tle_observations",
    )
    inclination_deg = models.FloatField()
    raan_deg = models.FloatField()
    eccentricity = models.FloatField()
    argument_of_perigee_deg = models.FloatField()
    mean_anomaly_deg = models.FloatField()
    mean_motion_rev_per_day = models.FloatField()
    bstar = models.FloatField()
    semi_major_axis_km = models.FloatField()
    approximate_altitude_km = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-epoch", "satellite_id")
        constraints = [
            models.UniqueConstraint(fields=("satellite", "epoch"), name="unique_satellite_tle_epoch"),
            models.CheckConstraint(condition=models.Q(eccentricity__gte=0, eccentricity__lt=1), name="tle_eccentricity_range"),
            models.CheckConstraint(condition=models.Q(mean_motion_rev_per_day__gt=0), name="tle_mean_motion_positive"),
        ]
        indexes = [models.Index(fields=("satellite", "-epoch"), name="tle_sat_epoch_idx")]

    def __str__(self):
        return f"{self.satellite.name} TLE at {self.epoch.isoformat()}"
