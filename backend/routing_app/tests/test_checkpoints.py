"""Unit tests for checkpoint generation intervals and ETA calculations."""

from datetime import datetime, timezone
from django.test import SimpleTestCase

from routing_app.services.checkpoints import generate_checkpoints


class CheckpointGenerationTests(SimpleTestCase):
    def setUp(self):
        self.geometry = [
            [41.8781, -87.6298],
            [41.6000, -88.4000],
            [41.5000, -89.5000],
            [41.5868, -93.6250],
        ]
        self.departure = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)

    def test_intervals_10_25_50_miles_and_segment_sum(self):
        for interval in (10, 25, 50):
            cps = generate_checkpoints(
                geometry=self.geometry,
                total_distance_miles=120.0,
                total_duration_minutes=120.0,
                departure_dt=self.departure,
                interval_miles=interval,
            )
            self.assertEqual(cps[0]["mile_marker"], 0.0)
            self.assertEqual(cps[-1]["mile_marker"], 120.0)
            self.assertAlmostEqual(
                sum(cp["segment_miles"] for cp in cps),
                120.0,
                places=1,
            )
            # ETA progresses monotonically from departure to departure + 120 mins
            self.assertEqual(cps[0]["cumulative_minutes"], 0.0)
            self.assertEqual(cps[-1]["cumulative_minutes"], 120.0)
            self.assertIn("2026-12-15T10:00:00", cps[-1]["estimated_arrival"])

    def test_invalid_interval_raises(self):
        with self.assertRaises(ValueError):
            generate_checkpoints(
                geometry=self.geometry,
                total_distance_miles=100.0,
                total_duration_minutes=100.0,
                departure_dt=self.departure,
                interval_miles=15,
            )
