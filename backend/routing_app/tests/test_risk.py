"""Unit tests for weather risk thresholds, load-based wind rules, and missing data."""

from django.test import SimpleTestCase

from routing_app.services.risk import (
    RISK_HIGH,
    RISK_LOW,
    RISK_MODERATE,
    RISK_NO_TRAVEL,
    RISK_SEVERE,
    RISK_UNKNOWN,
    calculate_checkpoint_risk,
    summarize_route_risk,
)


class RiskCalculationTests(SimpleTestCase):
    def test_scenario_1_normal_weather_conditions(self):
        res = calculate_checkpoint_risk(
            wind_mph=12.0,
            rain_in_hr=0.02,
            snow_in_hr=0.0,
            load_weight_lbs=38000,
        )
        self.assertEqual(res.overall_risk, RISK_LOW)
        self.assertEqual(res.risk_score, 1)
        self.assertIsNone(res.load_rule_applied)

    def test_scenario_2_high_wind_conditions_standard_load(self):
        # Wind 35-44 mph with <= 40,000 lbs -> High
        res = calculate_checkpoint_risk(
            wind_mph=40.0,
            rain_in_hr=0.0,
            snow_in_hr=0.0,
            load_weight_lbs=35000,
        )
        self.assertEqual(res.wind_risk, RISK_HIGH)
        self.assertEqual(res.effective_wind_risk, RISK_HIGH)
        self.assertEqual(res.overall_risk, RISK_HIGH)
        self.assertIsNone(res.load_rule_applied)

    def test_scenario_3_severe_wind_conditions_light_load(self):
        # Wind 45-54 mph with <= 30,000 lbs -> Severe
        res = calculate_checkpoint_risk(
            wind_mph=48.0,
            rain_in_hr=0.0,
            snow_in_hr=0.0,
            load_weight_lbs=25000,
        )
        self.assertEqual(res.wind_risk, RISK_SEVERE)
        self.assertEqual(res.overall_risk, RISK_SEVERE)
        self.assertIsNone(res.load_rule_applied)

    def test_scenario_4_wind_55_plus_no_travel_any_load(self):
        for weight in (5000, 25000, 45000):
            res = calculate_checkpoint_risk(
                wind_mph=55.0,
                rain_in_hr=0.0,
                snow_in_hr=0.0,
                load_weight_lbs=weight,
            )
            self.assertEqual(res.overall_risk, RISK_NO_TRAVEL)
            self.assertIsNotNone(res.load_rule_applied)

    def test_scenario_5_heavy_rainfall_thresholds(self):
        self.assertEqual(
            calculate_checkpoint_risk(5.0, 0.09, 0.0, 30000).rain_risk, RISK_LOW
        )
        self.assertEqual(
            calculate_checkpoint_risk(5.0, 0.15, 0.0, 30000).rain_risk, RISK_MODERATE
        )
        self.assertEqual(
            calculate_checkpoint_risk(5.0, 0.40, 0.0, 30000).rain_risk, RISK_HIGH
        )
        self.assertEqual(
            calculate_checkpoint_risk(5.0, 0.75, 0.0, 30000).rain_risk, RISK_SEVERE
        )
        res = calculate_checkpoint_risk(5.0, 1.05, 0.0, 30000)
        self.assertEqual(res.rain_risk, RISK_NO_TRAVEL)
        self.assertEqual(res.overall_risk, RISK_NO_TRAVEL)

    def test_scenario_6_heavy_snowfall_thresholds(self):
        self.assertEqual(
            calculate_checkpoint_risk(5.0, 0.0, 0.4, 30000).snow_risk, RISK_LOW
        )
        self.assertEqual(
            calculate_checkpoint_risk(5.0, 0.0, 0.8, 30000).snow_risk, RISK_MODERATE
        )
        self.assertEqual(
            calculate_checkpoint_risk(5.0, 0.0, 1.5, 30000).snow_risk, RISK_HIGH
        )
        self.assertEqual(
            calculate_checkpoint_risk(5.0, 0.0, 2.5, 30000).snow_risk, RISK_SEVERE
        )
        res = calculate_checkpoint_risk(5.0, 0.0, 3.2, 30000)
        self.assertEqual(res.snow_risk, RISK_NO_TRAVEL)
        self.assertEqual(res.overall_risk, RISK_NO_TRAVEL)

    def test_scenario_7_and_8_load_based_wind_restrictions(self):
        # 45-54 mph + load == 30,000 lbs (not > 30,000) -> remains Severe
        boundary_30k = calculate_checkpoint_risk(47.0, 0.0, 0.0, 30000)
        self.assertEqual(boundary_30k.overall_risk, RISK_SEVERE)

        # 45-54 mph + load > 30,000 lbs -> escalated to No Travel
        over_30k = calculate_checkpoint_risk(47.0, 0.0, 0.0, 30001)
        self.assertEqual(over_30k.overall_risk, RISK_NO_TRAVEL)
        self.assertIn(">30,000", over_30k.load_rule_applied)

        # 35-44 mph + load == 40,000 lbs (not > 40,000) -> remains High
        boundary_40k = calculate_checkpoint_risk(38.0, 0.0, 0.0, 40000)
        self.assertEqual(boundary_40k.overall_risk, RISK_HIGH)

        # 35-44 mph + load > 40,000 lbs -> escalated to Severe
        over_40k = calculate_checkpoint_risk(38.0, 0.0, 0.0, 40500)
        self.assertEqual(over_40k.overall_risk, RISK_SEVERE)
        self.assertIn(">40,000", over_40k.load_rule_applied)

    def test_most_severe_condition_wins(self):
        # Low wind, moderate rain, severe snow -> overall Severe
        res = calculate_checkpoint_risk(10.0, 0.15, 2.2, 35000)
        self.assertEqual(res.overall_risk, RISK_SEVERE)
        self.assertEqual(res.primary_hazard, "Snow")

    def test_scenario_10_missing_weather_data(self):
        res = calculate_checkpoint_risk(
            wind_mph=None,
            rain_in_hr=None,
            snow_in_hr=None,
            load_weight_lbs=35000,
            weather_available=False,
        )
        self.assertEqual(res.overall_risk, RISK_UNKNOWN)
        self.assertIsNone(res.risk_score)

        # Route summary should handle Unknown checkpoints cleanly without crashing
        summary = summarize_route_risk(
            [
                {
                    "mile_marker": 0.0,
                    "segment_miles": 25.0,
                    "weather": {},
                    "risk": res.to_dict(),
                },
                {
                    "mile_marker": 25.0,
                    "segment_miles": 25.0,
                    "weather": {"wind_mph": 10.0, "rain_in_hr": 0.0, "snow_in_hr": 0.0},
                    "risk": calculate_checkpoint_risk(10.0, 0.0, 0.0, 35000).to_dict(),
                },
            ]
        )
        self.assertEqual(summary["unknown_checkpoints"], 1)
        self.assertEqual(summary["unknown_miles"], 25.0)
        self.assertEqual(summary["average_risk"], 1.0)
