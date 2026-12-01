from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower


class Satellite(models.Model):
    class ObjectType(models.TextChoices):
        PAYLOAD = "PAYLOAD", "Payload"
        ROCKET_BODY = "ROCKET_BODY", "Rocket body"
        DEBRIS = "DEBRIS", "Debris"
        UNKNOWN = "UNKNOWN", "Unknown"

    norad_catalog_id = models.PositiveIntegerField(unique=True)
    name = models.CharField(max_length=128)
    international_designator = models.CharField(max_length=16, blank=True)
    object_type = models.CharField(max_length=16, choices=ObjectType.choices, default=ObjectType.UNKNOWN)
    launch_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name", "norad_catalog_id")
        constraints = [
            models.CheckConstraint(
                condition=Q(norad_catalog_id__gte=1),
                name="satellite_norad_catalog_id_positive",
            ),
            models.UniqueConstraint(
                Lower("international_designator"),
                condition=~Q(international_designator=""),
                name="satellite_designator_case_insensitive_unique",
            ),
        ]

    def __str__(self):
        return f"{self.name} (NORAD {self.norad_catalog_id})"
