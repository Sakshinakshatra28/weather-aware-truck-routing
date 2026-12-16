"""DRF serializers for input validation across routing, weather, risk, and recommendation endpoints."""

from datetime import datetime, timezone
from rest_framework import serializers


class PlanRouteRequestSerializer(serializers.Serializer):
    origin = serializers.CharField(
        min_length=2,
        max_length=200,
        trim_whitespace=True,
        error_messages={"blank": "Origin location is required."},
    )
    destination = serializers.CharField(
        min_length=2,
        max_length=200,
        trim_whitespace=True,
        error_messages={"blank": "Destination location is required."},
    )
    departure_date = serializers.DateField(
        input_formats=["%Y-%m-%d"],
        error_messages={"invalid": "Departure date must be in YYYY-MM-DD format."},
    )
    departure_time = serializers.TimeField(
        input_formats=["%H:%M", "%H:%M:%S"],
        error_messages={"invalid": "Departure time must be in HH:MM format."},
    )
    load_weight_lbs = serializers.FloatField(
        min_value=1.0,
        max_value=200000.0,
        error_messages={
            "min_value": "Truck load weight must be greater than 0 lbs.",
            "max_value": "Truck load weight cannot exceed 200,000 lbs.",
        },
    )
    checkpoint_interval_miles = serializers.ChoiceField(
        choices=[10, 25, 50],
        default=25,
    )

    def validate(self, attrs):
        if attrs["origin"].strip().lower() == attrs["destination"].strip().lower():
            raise serializers.ValidationError(
                {"destination": "Origin and destination must be different locations."}
            )
        departure_dt = datetime.combine(
            attrs["departure_date"], attrs["departure_time"], tzinfo=timezone.utc
        )
        attrs["departure_datetime_utc"] = departure_dt
        return attrs


class RiskCalculateItemSerializer(serializers.Serializer):
    wind_mph = serializers.FloatField(min_value=0.0, required=False, allow_null=True)
    rain_in_hr = serializers.FloatField(min_value=0.0, required=False, allow_null=True)
    snow_in_hr = serializers.FloatField(min_value=0.0, required=False, allow_null=True)
    load_weight_lbs = serializers.FloatField(min_value=0.0, max_value=200000.0)
    weather_available = serializers.BooleanField(default=True)


class WeatherForecastQuerySerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90.0, max_value=90.0)
    lon = serializers.FloatField(min_value=-180.0, max_value=180.0)
    target_datetime = serializers.DateTimeField()
    load_weight_lbs = serializers.FloatField(
        min_value=0.0, max_value=200000.0, default=35000.0
    )


class RouteGenerateSerializer(serializers.Serializer):
    origin = serializers.CharField(min_length=2, max_length=200)
    destination = serializers.CharField(min_length=2, max_length=200)
    departure_datetime = serializers.DateTimeField(required=False)
    checkpoint_interval_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)


class RouteRecommendSerializer(serializers.Serializer):
    routes = serializers.ListField(
        child=serializers.DictField(),
        min_length=1,
    )
