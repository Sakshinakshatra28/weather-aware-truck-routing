"""REST API views for Weather-Aware Truck Routing."""

from __future__ import annotations

from datetime import datetime, timezone

from django.conf import settings
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    PlanRouteRequestSerializer,
    RiskCalculateItemSerializer,
    RouteGenerateSerializer,
    RouteRecommendSerializer,
    WeatherForecastQuerySerializer,
)
from .services.checkpoints import generate_checkpoints
from .services.geocoding import GeocodingError, geocode_location
from .services.recommendation import recommend_routes
from .services.risk import calculate_checkpoint_risk, summarize_route_risk
from .services.routing import RoutingServiceError, generate_alternative_routes
from .services.weather import (
    WeatherServiceError,
    enrich_routes_with_weather_and_heatmap,
)


class HealthCheckView(APIView):
    """GET /api/health/ - Service readiness & configured provider summary."""

    def get(self, request):
        return Response(
            {
                "status": "ok",
                "service": "weather-aware-truck-routing-api",
                "providers": {
                    "geocoding": "nominatim",
                    "routing": "openrouteservice" if settings.ORS_API_KEY else "osrm",
                    "weather": "open-meteo",
                    "mock_fallback_enabled": settings.ENABLE_MOCK_FALLBACK,
                },
            }
        )


class PlanRouteView(APIView):
    """
    POST /api/plan-route/
    Full pipeline: geocode -> 3 routes -> checkpoints -> time-aligned weather &
    0-48h heatmap -> risk calculation -> strict route recommendation.
    """

    def post(self, request):
        serializer = PlanRouteRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "error": "Invalid input parameters.",
                    "details": serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        departure_dt: datetime = data["departure_datetime_utc"]
        load_weight_lbs: float = float(data["load_weight_lbs"])
        interval_miles: int = int(data["checkpoint_interval_miles"])

        all_warnings: list[str] = []

        # 1. Geocode origin & destination
        try:
            origin_loc = geocode_location(data["origin"])
            dest_loc = geocode_location(data["destination"])
        except GeocodingError as exc:
            return Response(
                {"error": str(exc), "code": "GEOCODING_ERROR"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # 2. Generate 3 alternative routes
        try:
            routes, route_warnings = generate_alternative_routes(
                (origin_loc.lat, origin_loc.lon),
                (dest_loc.lat, dest_loc.lon),
            )
            all_warnings.extend(route_warnings)
        except RoutingServiceError as exc:
            return Response(
                {"error": str(exc), "code": "ROUTING_ERROR"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        # 3. Generate checkpoints at selected interval (10 / 25 / 50 miles)
        for route in routes:
            route["checkpoints"] = generate_checkpoints(
                geometry=route["geometry"],
                total_distance_miles=route["distance_miles"],
                total_duration_minutes=route["duration_minutes"],
                departure_dt=departure_dt,
                interval_miles=interval_miles,
            )

        # 4. Fetch ETA-aligned weather & 0-48h corridor heatmap
        try:
            routes, heatmap_by_route, weather_warnings = (
                enrich_routes_with_weather_and_heatmap(
                    routes=routes,
                    departure_dt=departure_dt,
                    load_weight_lbs=load_weight_lbs,
                )
            )
            all_warnings.extend(weather_warnings)
        except WeatherServiceError as exc:
            return Response(
                {"error": str(exc), "code": "WEATHER_ERROR"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        # 5. Summarize route risk
        for route in routes:
            route["risk_summary"] = summarize_route_risk(route["checkpoints"])

        # 6. Recommend best route strictly following assessment priority order
        recommendation = recommend_routes(routes)

        # Summarize data sources transparently (live vs mock vs unavailable)
        weather_sources = {
            cp["weather"].get("data_source", "unknown")
            for r in routes
            for cp in r["checkpoints"]
        }
        route_sources = {r.get("data_source", "unknown") for r in routes}

        return Response(
            {
                "origin": origin_loc.to_dict(),
                "destination": dest_loc.to_dict(),
                "request_params": {
                    "departure_date": data["departure_date"].isoformat(),
                    "departure_time": data["departure_time"].strftime("%H:%M"),
                    "departure_datetime_utc": departure_dt.isoformat(),
                    "load_weight_lbs": load_weight_lbs,
                    "checkpoint_interval_miles": interval_miles,
                },
                "routes": recommendation["ranked_routes"],
                "recommendation": {
                    "recommended_route_id": recommendation["recommended_route_id"],
                    "recommended_route_name": recommendation["recommended_route_name"],
                    "all_routes_unsafe": recommendation["all_routes_unsafe"],
                    "explanation": recommendation["explanation"],
                    "priority_order": recommendation["priority_order"],
                },
                "heatmap": heatmap_by_route,
                "data_sources": {
                    "geocoding": sorted({origin_loc.data_source, dest_loc.data_source}),
                    "routing": sorted(route_sources),
                    "weather": sorted(weather_sources),
                },
                "warnings": all_warnings,
            },
            status=status.HTTP_200_OK,
        )


class GenerateRoutesView(APIView):
    """POST /api/routes/generate/ - Generate 3 alternative routes and checkpoints."""

    def post(self, request):
        serializer = RouteGenerateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid route request.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        departure_dt = data.get("departure_datetime") or datetime.now(timezone.utc)
        if departure_dt.tzinfo is None:
            departure_dt = departure_dt.replace(tzinfo=timezone.utc)

        try:
            origin_loc = geocode_location(data["origin"])
            dest_loc = geocode_location(data["destination"])
            routes, warnings = generate_alternative_routes(
                (origin_loc.lat, origin_loc.lon),
                (dest_loc.lat, dest_loc.lon),
            )
        except GeocodingError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except RoutingServiceError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        for route in routes:
            route["checkpoints"] = generate_checkpoints(
                geometry=route["geometry"],
                total_distance_miles=route["distance_miles"],
                total_duration_minutes=route["duration_minutes"],
                departure_dt=departure_dt,
                interval_miles=data["checkpoint_interval_miles"],
            )

        return Response(
            {
                "origin": origin_loc.to_dict(),
                "destination": dest_loc.to_dict(),
                "routes": routes,
                "warnings": warnings,
            }
        )


class WeatherForecastView(APIView):
    """POST /api/weather/forecast/ - Retrieve weather and risk for a single coordinate & time."""

    def post(self, request):
        serializer = WeatherForecastQuerySerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid weather query.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        target_dt = data["target_datetime"]
        if target_dt.tzinfo is None:
            target_dt = target_dt.replace(tzinfo=timezone.utc)

        synthetic_route = {
            "id": "single-query",
            "name": "Single Point Query",
            "distance_miles": 10.0,
            "duration_minutes": 15.0,
            "geometry": [
                [data["lat"], data["lon"]],
                [data["lat"] + 0.01, data["lon"] + 0.01],
            ],
            "checkpoints": [
                {
                    "index": 0,
                    "label": "Query Point",
                    "lat": data["lat"],
                    "lon": data["lon"],
                    "mile_marker": 0.0,
                    "segment_miles": 10.0,
                    "cumulative_minutes": 0.0,
                    "estimated_arrival": target_dt.isoformat(),
                    "estimated_arrival_display": target_dt.strftime("%Y-%m-%d %H:%M UTC"),
                }
            ],
        }

        try:
            enriched, _, warnings = enrich_routes_with_weather_and_heatmap(
                routes=[synthetic_route],
                departure_dt=target_dt,
                load_weight_lbs=float(data["load_weight_lbs"]),
            )
        except WeatherServiceError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        cp = enriched[0]["checkpoints"][0]
        return Response(
            {
                "lat": cp["lat"],
                "lon": cp["lon"],
                "target_datetime": cp["estimated_arrival"],
                "weather": cp["weather"],
                "risk": cp["risk"],
                "warnings": warnings,
            }
        )


class CalculateRiskView(APIView):
    """POST /api/risk/calculate/ - Calculate weather + load-based risk for given readings."""

    def post(self, request):
        serializer = RiskCalculateItemSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid risk calculation payload.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )
        data = serializer.validated_data
        result = calculate_checkpoint_risk(
            wind_mph=data.get("wind_mph"),
            rain_in_hr=data.get("rain_in_hr"),
            snow_in_hr=data.get("snow_in_hr"),
            load_weight_lbs=float(data["load_weight_lbs"]),
            weather_available=bool(data.get("weather_available", True)),
        )
        return Response(result.to_dict())


class RecommendRoutesView(APIView):
    """POST /api/routes/recommend/ - Compare pre-evaluated routes and return recommendation."""

    def post(self, request):
        serializer = RouteRecommendSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid routes payload.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            result = recommend_routes(serializer.validated_data["routes"])
        except (KeyError, TypeError, ValueError) as exc:
            return Response(
                {"error": f"Malformed route data: {exc}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(result)
