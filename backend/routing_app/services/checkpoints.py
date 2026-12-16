"""
Checkpoint generation service.

Slices a route polyline into evenly spaced checkpoints (10, 25, or 50 miles),
computes cumulative travel duration, estimated arrival timestamp (UTC ISO),
and Voronoi segment mileage so checkpoint mileage sums exactly to route distance.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

EARTH_RADIUS_MILES = 3958.7613
ALLOWED_INTERVALS = {10, 25, 50}


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two lat/lon points in statute miles."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_MILES * c


def _interpolate_point(
    p1: tuple[float, float], p2: tuple[float, float], fraction: float
) -> tuple[float, float]:
    lat = p1[0] + (p2[0] - p1[0]) * fraction
    lon = p1[1] + (p2[1] - p1[1]) * fraction
    return (lat, lon)


def _sample_point_at_distance(
    coords: list[tuple[float, float]],
    cumulative_dists: list[float],
    target_mile: float,
) -> tuple[float, float]:
    if target_mile <= 0 or len(coords) == 1:
        return coords[0]
    if target_mile >= cumulative_dists[-1]:
        return coords[-1]

    for idx in range(1, len(cumulative_dists)):
        d_prev = cumulative_dists[idx - 1]
        d_curr = cumulative_dists[idx]
        if d_curr >= target_mile:
            seg_len = d_curr - d_prev
            if seg_len <= 1e-9:
                return coords[idx]
            frac = (target_mile - d_prev) / seg_len
            return _interpolate_point(coords[idx - 1], coords[idx], frac)

    return coords[-1]


def generate_checkpoints(
    geometry: list[list[float]],
    total_distance_miles: float,
    total_duration_minutes: float,
    departure_dt: datetime,
    interval_miles: int = 25,
) -> list[dict[str, Any]]:
    """
    Generate checkpoints along `geometry` ([lat, lon] pairs) every `interval_miles`.

    Always includes Mile 0 (Origin) and the final milepost (Destination).
    """
    if interval_miles not in ALLOWED_INTERVALS:
        raise ValueError(
            f"Unsupported checkpoint interval {interval_miles}. Must be one of {sorted(ALLOWED_INTERVALS)}."
        )
    if not geometry or len(geometry) < 2:
        raise ValueError("Route geometry must contain at least 2 coordinate points.")

    if departure_dt.tzinfo is None:
        departure_dt = departure_dt.replace(tzinfo=timezone.utc)

    coords: list[tuple[float, float]] = [(float(pt[0]), float(pt[1])) for pt in geometry]

    # Compute cumulative haversine distance along polyline vertices
    raw_cum: list[float] = [0.0]
    for idx in range(1, len(coords)):
        seg = haversine_miles(
            coords[idx - 1][0], coords[idx - 1][1], coords[idx][0], coords[idx][1]
        )
        raw_cum.append(raw_cum[-1] + seg)

    raw_total = raw_cum[-1]
    effective_total = (
        float(total_distance_miles) if total_distance_miles > 0 else raw_total
    )

    if raw_total > 1e-6:
        scale = effective_total / raw_total
        scaled_cum = [d * scale for d in raw_cum]
    else:
        scaled_cum = raw_cum

    # Build target mile markers: 0, interval, 2*interval, ..., effective_total
    mile_markers: list[float] = [0.0]
    next_mile = float(interval_miles)
    while next_mile < effective_total - 0.5:
        mile_markers.append(round(next_mile, 2))
        next_mile += float(interval_miles)

    if effective_total > 0.05:
        mile_markers.append(round(effective_total, 2))

    # Assign Voronoi segment lengths so sum(segment_miles) == effective_total
    segment_miles_list: list[float] = []
    n = len(mile_markers)
    for i in range(n):
        if n == 1:
            segment_miles_list.append(round(effective_total, 2))
        elif i == 0:
            segment_miles_list.append(round((mile_markers[1] - mile_markers[0]) / 2.0, 2))
        elif i == n - 1:
            segment_miles_list.append(
                round(effective_total - (mile_markers[i - 1] + mile_markers[i]) / 2.0, 2)
            )
        else:
            left_mid = (mile_markers[i - 1] + mile_markers[i]) / 2.0
            right_mid = (mile_markers[i] + mile_markers[i + 1]) / 2.0
            segment_miles_list.append(round(right_mid - left_mid, 2))

    checkpoints: list[dict[str, Any]] = []
    for idx, mile in enumerate(mile_markers):
        lat, lon = _sample_point_at_distance(coords, scaled_cum, mile)
        progress = (mile / effective_total) if effective_total > 0 else 0.0
        cum_minutes = round(progress * total_duration_minutes, 1)
        eta_dt = departure_dt + timedelta(minutes=cum_minutes)

        if idx == 0:
            label = "Origin"
        elif idx == n - 1:
            label = "Destination"
        else:
            label = f"Mile {int(round(mile))}"

        checkpoints.append(
            {
                "index": idx,
                "label": label,
                "lat": round(lat, 5),
                "lon": round(lon, 5),
                "mile_marker": round(mile, 2),
                "segment_miles": segment_miles_list[idx],
                "cumulative_minutes": cum_minutes,
                "estimated_arrival": eta_dt.isoformat(),
                "estimated_arrival_display": eta_dt.strftime("%Y-%m-%d %H:%M UTC"),
            }
        )

    return checkpoints
