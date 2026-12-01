from rest_framework import serializers

from .models import TLEObservation
from .tle import TLEValidationError, parse_tle


class TLEObservationSerializer(serializers.ModelSerializer):
    norad_catalog_id = serializers.IntegerField(source="satellite.norad_catalog_id", read_only=True)

    class Meta:
        model = TLEObservation
        fields = (
            "id", "satellite", "norad_catalog_id", "epoch", "line1", "line2", "source",
            "source_reference", "inclination_deg", "raan_deg", "eccentricity",
            "argument_of_perigee_deg", "mean_anomaly_deg", "mean_motion_rev_per_day",
            "bstar", "semi_major_axis_km", "approximate_altitude_km", "created_at",
        )
        read_only_fields = (
            "id", "epoch", "norad_catalog_id", "inclination_deg", "raan_deg", "eccentricity",
            "argument_of_perigee_deg", "mean_anomaly_deg", "mean_motion_rev_per_day", "bstar",
            "semi_major_axis_km", "approximate_altitude_km", "created_at",
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        try:
            parsed = parse_tle(attrs["line1"], attrs["line2"])
        except TLEValidationError as exc:
            raise serializers.ValidationError({"tle": str(exc)}) from exc

        satellite = attrs["satellite"]
        if satellite.norad_catalog_id != parsed["norad_catalog_id"]:
            raise serializers.ValidationError({"satellite": "Satellite catalog ID does not match the TLE lines."})
        if TLEObservation.objects.filter(satellite=satellite, epoch=parsed["epoch"]).exists():
            raise serializers.ValidationError({"epoch": "This satellite already has a TLE at this epoch."})

        attrs["_parsed_tle"] = parsed
        return attrs

    def create(self, validated_data):
        parsed = validated_data.pop("_parsed_tle")
        satellite = validated_data.pop("satellite")
        parsed.pop("norad_catalog_id")
        request = self.context.get("request")
        return TLEObservation.objects.create(
            satellite=satellite,
            imported_by=request.user if request and request.user.is_authenticated else None,
            **validated_data,
            **parsed,
        )
