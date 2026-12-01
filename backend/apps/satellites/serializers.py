from rest_framework import serializers

from .models import Satellite


class SatelliteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Satellite
        fields = (
            "id",
            "norad_catalog_id",
            "name",
            "international_designator",
            "object_type",
            "launch_date",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name cannot be blank.")
        return value

    def validate_norad_catalog_id(self, value):
        if value < 1:
            raise serializers.ValidationError("NORAD catalog ID must be positive.")
        return value

    def validate_international_designator(self, value):
        value = value.strip().upper()
        if value and Satellite.objects.filter(international_designator__iexact=value).exclude(
            pk=getattr(self.instance, "pk", None)
        ).exists():
            raise serializers.ValidationError("This international designator is already catalogued.")
        return value
