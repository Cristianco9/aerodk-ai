from rest_framework import serializers

from .models import DailySpaceWeather


class DailySpaceWeatherSerializer(serializers.ModelSerializer):
    ap_index = serializers.DecimalField(max_digits=5, decimal_places=1, coerce_to_string=False)

    class Meta:
        model = DailySpaceWeather
        fields = (
            "id", "observation_date", "f107_sfu", "ap_index", "source",
            "source_reference", "created_at",
        )
        read_only_fields = ("id", "created_at")

    def validate_f107_sfu(self, value):
        if value <= 0:
            raise serializers.ValidationError("F10.7 flux must be greater than zero.")
        return value

    def validate_ap_index(self, value):
        if not 0 <= value <= 400:
            raise serializers.ValidationError("Ap index must be between 0 and 400, with up to one decimal place.")
        return value

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if DailySpaceWeather.objects.filter(
            observation_date=attrs["observation_date"], source=attrs.get("source", "NOAA SWPC")
        ).exists():
            raise serializers.ValidationError({"observation_date": "This source already has a record for this date."})
        return attrs

    def create(self, validated_data):
        request = self.context.get("request")
        return DailySpaceWeather.objects.create(
            imported_by=request.user if request and request.user.is_authenticated else None,
            **validated_data,
        )
