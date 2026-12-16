"""API integration tests covering invalid locations, API failures, and full pipeline."""

from unittest.mock import patch
from django.test import override_settings
from rest_framework.test import APITestCase

from routing_app.services.geocoding import GeocodedLocation, GeocodingError


def _mock_osrm_response(coords, distance_m=321868.8, duration_s=18000.0):
    return {
        "code": "Ok",
        "routes": [
            {
                "distance": distance_m,
                "duration": duration_s,
                "geometry": {"coordinates": coords},
            },
            {
                "distance": distance_m * 1.06,
                "duration": duration_s * 1.05,
                "geometry": {
                    "coordinates": [[c[0], c[1] + 0.35] if 0 < i < len(coords) - 1 else c for i, c in enumerate(coords)]
                },
            },
            {
                "distance": distance_m * 1.11,
                "duration": duration_s * 1.10,
                "geometry": {
                    "coordinates": [[c[0], c[1] - 0.35] if 0 < i < len(coords) - 1 else c for i, c in enumerate(coords)]
                },
            },
        ],
    }


def _mock_open_meteo_for_coords(count: int):
    # 72 hours starting 2026-12-15T00:00
    times = []
    for day in (15, 16, 17):
        for hr in range(24):
            times.append(f"2026-12-{day:02d}T{hr:02d}:00")
    item = {
        "hourly_units": {
            "wind_speed_10m": "mp/h",
            "wind_gusts_10m": "mp/h",
            "rain": "inch",
            "snowfall": "cm",
            "temperature_2m": "°F",
        },
        "hourly": {
            "time": times,
            "wind_speed_10m": [14.0] * len(times),
            "wind_gusts_10m": [20.0] * len(times),
            "rain": [0.0] * len(times),
            "snowfall": [0.0] * len(times),
            "temperature_2m": [42.0] * len(times),
            "weather_code": [1] * len(times),
            "cloud_cover": [25] * len(times),
            "visibility": [16000] * len(times),
        },
    }
    return [item for _ in range(count)]


class RoutingApiTests(APITestCase):
    def test_health_endpoint(self):
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["status"], "ok")

    def test_scenario_11_invalid_location_returns_400(self):
        with patch("routing_app.views.geocode_location", side_effect=GeocodingError("Location 'xyz123invalid' not found")):
            resp = self.client.post(
                "/api/plan-route/",
                {
                    "origin": "xyz123invalid",
                    "destination": "Denver, CO",
                    "departure_date": "2026-12-15",
                    "departure_time": "08:00",
                    "load_weight_lbs": 35000,
                    "checkpoint_interval_miles": 25,
                },
                format="json",
            )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data["code"], "GEOCODING_ERROR")

    def test_validation_rejects_same_origin_destination_and_bad_weight(self):
        resp = self.client.post(
            "/api/plan-route/",
            {
                "origin": "Chicago, IL",
                "destination": "Chicago, IL",
                "departure_date": "2026-12-15",
                "departure_time": "08:00",
                "load_weight_lbs": -500,
                "checkpoint_interval_miles": 25,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_risk_calculate_endpoint(self):
        resp = self.client.post(
            "/api/risk/calculate/",
            {
                "wind_mph": 48.0,
                "rain_in_hr": 0.0,
                "snow_in_hr": 0.0,
                "load_weight_lbs": 35000,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["overall_risk"], "No Travel")

    def test_scenario_12_api_failure_with_fallback_disabled_returns_502(self):
        import requests as req_lib

        with (
            patch(
                "routing_app.views.geocode_location",
                side_effect=[
                    GeocodedLocation("Chicago, IL", "Chicago, IL", 41.8781, -87.6298, "live"),
                    GeocodedLocation("Des Moines, IA", "Des Moines, IA", 41.5868, -93.6250, "live"),
                ],
            ),
            patch("routing_app.services.routing.requests.get", side_effect=req_lib.Timeout("OSRM timeout")),
            override_settings(ENABLE_MOCK_FALLBACK=False),
        ):
            resp = self.client.post(
                "/api/plan-route/",
                {
                    "origin": "Chicago, IL",
                    "destination": "Des Moines, IA",
                    "departure_date": "2026-12-15",
                    "departure_time": "08:00",
                    "load_weight_lbs": 35000,
                    "checkpoint_interval_miles": 50,
                },
                format="json",
            )
        self.assertEqual(resp.status_code, 502)
        self.assertEqual(resp.data["code"], "ROUTING_ERROR")

    def test_scenario_12_api_failure_with_fallback_enabled_returns_mock_data_tagged(self):
        import requests as req_lib

        with (
            patch(
                "routing_app.views.geocode_location",
                side_effect=[
                    GeocodedLocation("Chicago, IL", "Chicago, IL", 41.8781, -87.6298, "live"),
                    GeocodedLocation("Des Moines, IA", "Des Moines, IA", 41.5868, -93.6250, "live"),
                ],
            ),
            patch("routing_app.services.routing.requests.get", side_effect=req_lib.ConnectionError("Offline")),
            patch("routing_app.services.weather.requests.get", side_effect=req_lib.ConnectionError("Offline")),
            override_settings(ENABLE_MOCK_FALLBACK=True),
        ):
            resp = self.client.post(
                "/api/plan-route/",
                {
                    "origin": "Chicago, IL",
                    "destination": "Des Moines, IA",
                    "departure_date": "2026-12-15",
                    "departure_time": "08:00",
                    "load_weight_lbs": 35000,
                    "checkpoint_interval_miles": 50,
                },
                format="json",
            )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data["routes"]), 3)
        self.assertIn("mock", resp.data["data_sources"]["routing"])
        self.assertIn("mock", resp.data["data_sources"]["weather"])
        self.assertTrue(len(resp.data["warnings"]) >= 2)
        # Heatmap has 0..48h frames (49 hours)
        first_id = resp.data["routes"][0]["id"]
        self.assertEqual(len(resp.data["heatmap"][first_id]["hours"]), 49)

    def test_full_plan_route_live_mocked_apis(self):
        with (
            patch(
                "routing_app.views.geocode_location",
                side_effect=[
                    GeocodedLocation("Chicago, IL", "Chicago, IL, USA", 41.8781, -87.6298, "live"),
                    GeocodedLocation("Des Moines, IA", "Des Moines, IA, USA", 41.5868, -93.6250, "live"),
                ],
            ),
            patch(
                "routing_app.services.routing._fetch_osrm_routes",
                return_value=[
                    {
                        "id": "route-1",
                        "name": "Route 1 (Primary)",
                        "distance_miles": 330.0,
                        "duration_minutes": 300.0,
                        "geometry": [[41.8781, -87.6298], [41.5868, -93.6250]],
                        "data_source": "live",
                    },
                    {
                        "id": "route-2",
                        "name": "Route 2 (Northern/Alt A)",
                        "distance_miles": 345.0,
                        "duration_minutes": 315.0,
                        "geometry": [[41.8781, -87.6298], [42.1, -90.5], [41.5868, -93.6250]],
                        "data_source": "live",
                    },
                    {
                        "id": "route-3",
                        "name": "Route 3 (Southern/Alt B)",
                        "distance_miles": 355.0,
                        "duration_minutes": 330.0,
                        "geometry": [[41.8781, -87.6298], [41.1, -90.5], [41.5868, -93.6250]],
                        "data_source": "live",
                    },
                ],
            ),
            patch(
                "routing_app.services.weather._fetch_open_meteo_batch",
                side_effect=lambda coords, s, e: _mock_open_meteo_for_coords(len(coords)),
            ),
        ):
            resp = self.client.post(
                "/api/plan-route/",
                {
                    "origin": "Chicago, IL",
                    "destination": "Des Moines, IA",
                    "departure_date": "2026-12-15",
                    "departure_time": "08:00",
                    "load_weight_lbs": 38000,
                    "checkpoint_interval_miles": 25,
                },
                format="json",
            )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data["routes"]), 3)
        self.assertEqual(resp.data["recommendation"]["recommended_route_id"], "route-1")
        self.assertEqual(resp.data["data_sources"]["weather"], ["live"])
