"""Unit tests for strict route recommendation priority order."""

from django.test import SimpleTestCase

from routing_app.services.recommendation import recommend_routes


def _make_route(
    rid: str,
    name: str,
    duration_minutes: float,
    severe_miles: float = 0.0,
    high_miles: float = 0.0,
    average_risk: float = 1.0,
    no_travel_checkpoints: int = 0,
    no_travel_miles: float = 0.0,
):
    return {
        "id": rid,
        "name": name,
        "distance_miles": 300.0,
        "duration_minutes": duration_minutes,
        "risk_summary": {
            "is_safe": no_travel_checkpoints == 0,
            "has_no_travel": no_travel_checkpoints > 0,
            "no_travel_checkpoints": no_travel_checkpoints,
            "no_travel_miles": no_travel_miles,
            "severe_miles": severe_miles,
            "high_miles": high_miles,
            "average_risk": average_risk,
            "unknown_checkpoints": 0,
            "safety_warnings": ["Mile 100.0: Wind 58.0 mph"] if no_travel_checkpoints else [],
        },
    }


class RouteRecommendationTests(SimpleTestCase):
    def test_priority_1_fewest_severe_miles_beats_faster_route(self):
        r1 = _make_route("route-1", "Fast but Severe", duration_minutes=240, severe_miles=25.0, high_miles=0.0, average_risk=1.4)
        r2 = _make_route("route-2", "Safer Route", duration_minutes=320, severe_miles=0.0, high_miles=50.0, average_risk=1.9)
        r3 = _make_route("route-3", "Worst Severe", duration_minutes=260, severe_miles=50.0, high_miles=0.0, average_risk=1.8)

        rec = recommend_routes([r1, r2, r3])
        self.assertEqual(rec["recommended_route_id"], "route-2")
        self.assertFalse(rec["all_routes_unsafe"])

    def test_priority_2_fewest_high_miles_when_severe_tied(self):
        r1 = _make_route("route-1", "More High Miles", duration_minutes=200, severe_miles=0.0, high_miles=50.0, average_risk=1.3)
        r2 = _make_route("route-2", "Fewer High Miles", duration_minutes=290, severe_miles=0.0, high_miles=10.0, average_risk=1.8)
        r3 = _make_route("route-3", "Medium High Miles", duration_minutes=220, severe_miles=0.0, high_miles=25.0, average_risk=1.5)

        rec = recommend_routes([r1, r2, r3])
        self.assertEqual(rec["recommended_route_id"], "route-2")

    def test_priority_3_lowest_average_risk_when_severe_and_high_tied(self):
        r1 = _make_route("route-1", "Faster Higher Avg", duration_minutes=220, severe_miles=0.0, high_miles=0.0, average_risk=1.65)
        r2 = _make_route("route-2", "Lowest Avg Risk", duration_minutes=260, severe_miles=0.0, high_miles=0.0, average_risk=1.15)
        r3 = _make_route("route-3", "Mid Avg Risk", duration_minutes=240, severe_miles=0.0, high_miles=0.0, average_risk=1.40)

        rec = recommend_routes([r1, r2, r3])
        self.assertEqual(rec["recommended_route_id"], "route-2")

    def test_priority_4_shortest_travel_time_when_all_risks_tied(self):
        r1 = _make_route("route-1", "Longest", duration_minutes=300, severe_miles=0.0, high_miles=0.0, average_risk=1.2)
        r2 = _make_route("route-2", "Shortest", duration_minutes=245, severe_miles=0.0, high_miles=0.0, average_risk=1.2)
        r3 = _make_route("route-3", "Middle", duration_minutes=270, severe_miles=0.0, high_miles=0.0, average_risk=1.2)

        rec = recommend_routes([r1, r2, r3])
        self.assertEqual(rec["recommended_route_id"], "route-2")

    def test_no_travel_route_is_flagged_unsafe_and_deprioritized(self):
        r1 = _make_route("route-1", "No Travel Shortcut", duration_minutes=200, severe_miles=0.0, high_miles=0.0, average_risk=1.2, no_travel_checkpoints=1, no_travel_miles=25.0)
        r2 = _make_route("route-2", "Safe Detour", duration_minutes=320, severe_miles=25.0, high_miles=25.0, average_risk=2.1)
        r3 = _make_route("route-3", "Also No Travel", duration_minutes=250, severe_miles=0.0, high_miles=0.0, average_risk=1.4, no_travel_checkpoints=2, no_travel_miles=50.0)

        rec = recommend_routes([r1, r2, r3])
        self.assertEqual(rec["recommended_route_id"], "route-2")
        self.assertEqual(rec["ranked_routes"][1]["safety_status"], "UNSAFE - NO TRAVEL")
        self.assertIsNotNone(rec["ranked_routes"][1]["unsafe_reason"])

    def test_all_routes_unsafe_flag(self):
        r1 = _make_route("route-1", "R1", duration_minutes=200, no_travel_checkpoints=2, no_travel_miles=50.0)
        r2 = _make_route("route-2", "R2", duration_minutes=250, no_travel_checkpoints=1, no_travel_miles=25.0)
        r3 = _make_route("route-3", "R3", duration_minutes=300, no_travel_checkpoints=3, no_travel_miles=75.0)

        rec = recommend_routes([r1, r2, r3])
        self.assertTrue(rec["all_routes_unsafe"])
        self.assertIn("UNSAFE", rec["explanation"])
