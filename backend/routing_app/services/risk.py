"""
Weather risk & load-restriction calculation engine.

Implements exact Spotter AI assessment thresholds for Wind, Rain, Snow,
and Load-Based Wind Rules.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

RISK_LOW = "Low"
RISK_MODERATE = "Moderate"
RISK_HIGH = "High"
RISK_SEVERE = "Severe"
RISK_NO_TRAVEL = "No Travel"
RISK_UNKNOWN = "Unknown"

RISK_SCORE_MAP: dict[str, int] = {
    RISK_LOW: 1,
    RISK_MODERATE: 2,
    RISK_HIGH: 3,
    RISK_SEVERE: 4,
    RISK_NO_TRAVEL: 5,
}

SEVERITY_ORDER: list[str] = [
    RISK_LOW,
    RISK_MODERATE,
    RISK_HIGH,
    RISK_SEVERE,
    RISK_NO_TRAVEL,
]


def _max_risk(levels: list[str]) -> str:
    """Return the most severe risk level from a list of known risk strings."""
    valid = [lvl for lvl in levels if lvl in RISK_SCORE_MAP]
    if not valid:
        return RISK_UNKNOWN
    return max(valid, key=lambda lvl: RISK_SCORE_MAP[lvl])


def classify_wind_risk(wind_mph: Optional[float]) -> str:
    """
    Classify base wind speed (mph) before load-weight escalation:
      - Low: < 25 mph
      - Moderate: 25–34 mph (25 <= w < 35)
      - High: 35–44 mph (35 <= w < 45)
      - Severe: 45–54 mph (45 <= w < 55)
      - No Travel: >= 55 mph
    """
    if wind_mph is None:
        return RISK_UNKNOWN
    if wind_mph >= 55.0:
        return RISK_NO_TRAVEL
    if wind_mph >= 45.0:
        return RISK_SEVERE
    if wind_mph >= 35.0:
        return RISK_HIGH
    if wind_mph >= 25.0:
        return RISK_MODERATE
    return RISK_LOW


def classify_rain_risk(rain_in_hr: Optional[float]) -> str:
    """
    Classify rainfall intensity (in/hr):
      - Low: < 0.10 in/hr
      - Moderate: 0.10–0.25 in/hr
      - High: 0.25–0.50 in/hr (0.25 < r <= 0.50)
      - Severe: 0.50–1.00 in/hr (0.50 < r <= 1.00)
      - No Travel: > 1.00 in/hr
    """
    if rain_in_hr is None:
        return RISK_UNKNOWN
    if rain_in_hr > 1.00:
        return RISK_NO_TRAVEL
    if rain_in_hr > 0.50:
        return RISK_SEVERE
    if rain_in_hr > 0.25:
        return RISK_HIGH
    if rain_in_hr >= 0.10:
        return RISK_MODERATE
    return RISK_LOW


def classify_snow_risk(snow_in_hr: Optional[float]) -> str:
    """
    Classify snowfall intensity (in/hr):
      - Low: < 0.5 in/hr
      - Moderate: 0.5–1.0 in/hr
      - High: 1.0–2.0 in/hr (1.0 < s <= 2.0)
      - Severe: 2.0–3.0 in/hr (2.0 < s <= 3.0)
      - No Travel: > 3.0 in/hr
    """
    if snow_in_hr is None:
        return RISK_UNKNOWN
    if snow_in_hr > 3.0:
        return RISK_NO_TRAVEL
    if snow_in_hr > 2.0:
        return RISK_SEVERE
    if snow_in_hr > 1.0:
        return RISK_HIGH
    if snow_in_hr >= 0.5:
        return RISK_MODERATE
    return RISK_LOW


def apply_load_wind_rules(
    wind_mph: Optional[float],
    load_weight_lbs: float,
    base_wind_risk: str,
) -> tuple[str, Optional[str]]:
    """
    Apply truck load-based wind restrictions:
      - Wind >= 55 mph -> No Travel for any load.
      - Wind 45–54 mph AND load > 30,000 lbs -> No Travel.
      - Wind 35–44 mph AND load > 40,000 lbs -> Severe.
    Returns (effective_wind_risk, load_rule_description_or_None).
    """
    if wind_mph is None:
        return RISK_UNKNOWN, None

    if wind_mph >= 55.0:
        return (
            RISK_NO_TRAVEL,
            f"Wind {wind_mph:.1f} mph (>=55 mph): No Travel for any load",
        )

    if 45.0 <= wind_mph < 55.0 and load_weight_lbs > 30000:
        return (
            RISK_NO_TRAVEL,
            f"Wind {wind_mph:.1f} mph (45-54 mph) with {load_weight_lbs:,.0f} lb load (>30,000 lbs): No Travel",
        )

    if 35.0 <= wind_mph < 45.0 and load_weight_lbs > 40000:
        return (
            RISK_SEVERE,
            f"Wind {wind_mph:.1f} mph (35-44 mph) with {load_weight_lbs:,.0f} lb load (>40,000 lbs): Severe",
        )

    return base_wind_risk, None


@dataclass
class CheckpointRiskResult:
    overall_risk: str
    risk_score: Optional[int]
    wind_risk: str
    effective_wind_risk: str
    rain_risk: str
    snow_risk: str
    load_rule_applied: Optional[str]
    primary_hazard: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "overall_risk": self.overall_risk,
            "risk_score": self.risk_score,
            "wind_risk": self.wind_risk,
            "effective_wind_risk": self.effective_wind_risk,
            "rain_risk": self.rain_risk,
            "snow_risk": self.snow_risk,
            "load_rule_applied": self.load_rule_applied,
            "primary_hazard": self.primary_hazard,
            "reason": self.reason,
        }


def calculate_checkpoint_risk(
    wind_mph: Optional[float],
    rain_in_hr: Optional[float],
    snow_in_hr: Optional[float],
    load_weight_lbs: float,
    weather_available: bool = True,
) -> CheckpointRiskResult:
    """
    Calculate overall risk for a single checkpoint using weather thresholds
    and load-based rules, selecting the most severe applicable condition.
    """
    if not weather_available or (
        wind_mph is None and rain_in_hr is None and snow_in_hr is None
    ):
        return CheckpointRiskResult(
            overall_risk=RISK_UNKNOWN,
            risk_score=None,
            wind_risk=RISK_UNKNOWN,
            effective_wind_risk=RISK_UNKNOWN,
            rain_risk=RISK_UNKNOWN,
            snow_risk=RISK_UNKNOWN,
            load_rule_applied=None,
            primary_hazard="Unavailable",
            reason="Weather forecast unavailable for this checkpoint time/location.",
        )

    base_wind_risk = classify_wind_risk(wind_mph)
    effective_wind_risk, load_rule = apply_load_wind_rules(
        wind_mph, load_weight_lbs, base_wind_risk
    )
    rain_risk = classify_rain_risk(rain_in_hr)
    snow_risk = classify_snow_risk(snow_in_hr)

    overall_risk = _max_risk([effective_wind_risk, rain_risk, snow_risk])
    risk_score = RISK_SCORE_MAP.get(overall_risk)

    # Identify primary hazard driving the overall risk
    hazard_candidates: list[tuple[str, str]] = []
    if effective_wind_risk == overall_risk:
        hazard_candidates.append(
            ("Load + Wind" if load_rule else "Wind", effective_wind_risk)
        )
    if rain_risk == overall_risk:
        hazard_candidates.append(("Rain", rain_risk))
    if snow_risk == overall_risk:
        hazard_candidates.append(("Snow", snow_risk))

    if overall_risk == RISK_LOW:
        primary_hazard = "Clear / Mild"
        reason = (
            f"Favorable conditions (wind {wind_mph or 0:.1f} mph, "
            f"rain {rain_in_hr or 0:.2f} in/hr, snow {snow_in_hr or 0:.2f} in/hr)."
        )
    else:
        primary_hazard = ", ".join(name for name, _ in hazard_candidates) or "Weather"
        reasons = []
        if load_rule and effective_wind_risk == overall_risk:
            reasons.append(load_rule)
        elif effective_wind_risk == overall_risk and wind_mph is not None:
            reasons.append(f"Wind {wind_mph:.1f} mph ({effective_wind_risk})")
        if rain_risk == overall_risk and rain_in_hr is not None:
            reasons.append(f"Rain {rain_in_hr:.2f} in/hr ({rain_risk})")
        if snow_risk == overall_risk and snow_in_hr is not None:
            reasons.append(f"Snow {snow_in_hr:.2f} in/hr ({snow_risk})")
        reason = "; ".join(reasons) + "."

    return CheckpointRiskResult(
        overall_risk=overall_risk,
        risk_score=risk_score,
        wind_risk=base_wind_risk,
        effective_wind_risk=effective_wind_risk,
        rain_risk=rain_risk,
        snow_risk=snow_risk,
        load_rule_applied=load_rule,
        primary_hazard=primary_hazard,
        reason=reason,
    )


def summarize_route_risk(checkpoints: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Aggregate checkpoint risks into route-level mileage and score metrics.

    Each checkpoint contributes its `segment_miles` to its overall risk bucket,
    so mileage sums accurately to the route's total distance.
    """
    counts = {
        RISK_LOW: 0,
        RISK_MODERATE: 0,
        RISK_HIGH: 0,
        RISK_SEVERE: 0,
        RISK_NO_TRAVEL: 0,
        RISK_UNKNOWN: 0,
    }
    miles = {
        RISK_LOW: 0.0,
        RISK_MODERATE: 0.0,
        RISK_HIGH: 0.0,
        RISK_SEVERE: 0.0,
        RISK_NO_TRAVEL: 0.0,
        RISK_UNKNOWN: 0.0,
    }

    weighted_score_sum = 0.0
    scored_miles = 0.0
    unweighted_scores: list[int] = []
    safety_warnings: list[str] = []
    max_wind_mph = 0.0
    max_rain_in_hr = 0.0
    max_snow_in_hr = 0.0

    for cp in checkpoints:
        risk_info = cp.get("risk", {})
        level = risk_info.get("overall_risk", RISK_UNKNOWN)
        score = risk_info.get("risk_score")
        seg_miles = float(cp.get("segment_miles", 0.0))

        if level not in counts:
            level = RISK_UNKNOWN

        counts[level] += 1
        miles[level] += seg_miles

        weather = cp.get("weather") or {}
        if weather.get("wind_mph") is not None:
            max_wind_mph = max(max_wind_mph, float(weather["wind_mph"]))
        if weather.get("rain_in_hr") is not None:
            max_rain_in_hr = max(max_rain_in_hr, float(weather["rain_in_hr"]))
        if weather.get("snow_in_hr") is not None:
            max_snow_in_hr = max(max_snow_in_hr, float(weather["snow_in_hr"]))

        if score is not None:
            unweighted_scores.append(int(score))
            if seg_miles > 0:
                weighted_score_sum += float(score) * seg_miles
                scored_miles += seg_miles

        if level == RISK_NO_TRAVEL:
            mile_marker = cp.get("mile_marker", 0.0)
            eta = cp.get("estimated_arrival_display") or cp.get("estimated_arrival", "")
            reason = risk_info.get("reason", "No Travel condition triggered.")
            safety_warnings.append(
                f"Mile {mile_marker:.1f} ({eta}): {reason}"
            )

    if scored_miles > 0:
        average_risk = round(weighted_score_sum / scored_miles, 3)
    elif unweighted_scores:
        average_risk = round(sum(unweighted_scores) / len(unweighted_scores), 3)
    else:
        average_risk = 0.0

    no_travel_count = counts[RISK_NO_TRAVEL]
    is_safe = no_travel_count == 0

    return {
        "is_safe": is_safe,
        "has_no_travel": not is_safe,
        "no_travel_checkpoints": no_travel_count,
        "no_travel_miles": round(miles[RISK_NO_TRAVEL], 2),
        "severe_checkpoints": counts[RISK_SEVERE],
        "severe_miles": round(miles[RISK_SEVERE], 2),
        "high_checkpoints": counts[RISK_HIGH],
        "high_miles": round(miles[RISK_HIGH], 2),
        "moderate_checkpoints": counts[RISK_MODERATE],
        "moderate_miles": round(miles[RISK_MODERATE], 2),
        "low_checkpoints": counts[RISK_LOW],
        "low_miles": round(miles[RISK_LOW], 2),
        "unknown_checkpoints": counts[RISK_UNKNOWN],
        "unknown_miles": round(miles[RISK_UNKNOWN], 2),
        "average_risk": average_risk,
        "max_wind_mph": round(max_wind_mph, 1),
        "max_rain_in_hr": round(max_rain_in_hr, 2),
        "max_snow_in_hr": round(max_snow_in_hr, 2),
        "safety_warnings": safety_warnings,
    }
