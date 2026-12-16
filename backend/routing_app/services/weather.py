"""
Weather forecast service using Open-Meteo API.

Retrieves time-aligned hourly weather forecasts for:
  1. Every checkpoint at its specific estimated arrival time (ETA).
  2. Route corridor points across the 0–48 hour forecast slider window.

Handles unit normalization via `hourly_units`, missing/out-of-range forecast
timestamps gracefully, and optional deterministic mock fallback when external
APIs fail.
"""

from __future__ import annotations

import hashlib
import logging
import math
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import requests
from django.conf import settings
from django.core.cache import cache

from .risk import calculate_checkpoint_risk

logger = logging.getLogger(__name__)

CM_TO_INCH = 0.393701
MM_TO_INCH = 0.0393701
KMH_TO_MPH = 0.621371
MS_TO_MPH = 2.23694
KNOT_TO_MPH = 1.15078
METERS_TO_MILES = 0.000621371

WMO_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm w/ hail",
    99: "Severe thunderstorm",
}


class WeatherServiceError(Exception):
    """Raised when weather API fails and mock fallback is disabled."""


def _convert_wind_to_mph(value: Optional[float], unit: str) -> Optional[float]:
    if value is None:
        return None
    u = (unit or "mp/h").lower()
    if "km/h" in u or "kmh" in u:
        return round(value * KMH_TO_MPH, 1)
    if "m/s" in u:
        return round(value * MS_TO_MPH, 1)
    if "kn" in u:
        return round(value * KNOT_TO_MPH, 1)
    return round(value, 1)


def _convert_precip_to_in_hr(value: Optional[float], unit: str) -> Optional[float]:
    if value is None:
        return None
    u = (unit or "inch").lower()
    if u in {"cm", "cm/h"}:
        return round(value * CM_TO_INCH, 3)
    if u in {"mm", "mm/h"}:
        return round(value * MM_TO_INCH, 3)
    return round(value, 3)


def _convert_temp_to_f(value: Optional[float], unit: str) -> Optional[float]:
    if value is None:
        return None
    if "c" in (unit or "°f").lower() and "f" not in (unit or "").lower():
        return round((value * 9.0 / 5.0) + 32.0, 1)
    return round(value, 1)


def _parse_iso_utc(ts: str) -> datetime:
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _interpolate_hourly_series(
    times_dt: list[datetime],
    values: list[Optional[float]],
    target_dt: datetime,
) -> Optional[float]:
    """
    Linearly interpolate an hourly series at `target_dt`.
    Returns None if `target_dt` falls outside the forecast series or nearest values are None.
    """
    if not times_dt or not values:
        return None
    if target_dt < times_dt[0] or target_dt > times_dt[-1]:
        return None

    # Hourly grid is monotonic; find bracketing indices
    for idx in range(len(times_dt) - 1):
        t0 = times_dt[idx]
        t1 = times_dt[idx + 1]
        if t0 <= target_dt <= t1:
            v0 = values[idx]
            v1 = values[idx + 1]
            if v0 is None and v1 is None:
                return None
            if v0 is None:
                return float(v1)
            if v1 is None:
                return float(v0)
            span = (t1 - t0).total_seconds()
            if span <= 0:
                return float(v0)
            frac = (target_dt - t0).total_seconds() / span
            return float(v0) + (float(v1) - float(v0)) * frac

    if target_dt == times_dt[-1]:
        return float(values[-1]) if values[-1] is not None else None
    return None


def _nearest_hourly_value(
    times_dt: list[datetime],
    values: list[Optional[Any]],
    target_dt: datetime,
) -> Optional[Any]:
    if not times_dt or not values:
        return None
    if target_dt < times_dt[0] or target_dt > times_dt[-1]:
        return None
    best_idx = min(
        range(len(times_dt)),
        key=lambda i: abs((times_dt[i] - target_dt).total_seconds()),
    )
    return values[best_idx]


def _fetch_open_meteo_batch(
    coords: list[tuple[float, float]],
    start_date: str,
    end_date: str,
) -> list[dict[str, Any]]:
    """
    Fetch Open-Meteo hourly forecasts in chunks of 35 coordinates.
    Returns one forecast payload dict per coordinate in `coords`.
    """
    if not coords:
        return []

    url = f"{settings.OPEN_METEO_BASE_URL}/v1/forecast"
    results: list[dict[str, Any]] = []
    chunk_size = 35

    for start in range(0, len(coords), chunk_size):
        chunk = coords[start : start + chunk_size]
        lats = ",".join(f"{c[0]:.4f}" for c in chunk)
        lons = ",".join(f"{c[1]:.4f}" for c in chunk)
        raw_key = f"om:{lats}:{lons}:{start_date}:{end_date}"
        cache_key = "om:" + hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:32]
        cached = cache.get(cache_key)
        if cached is not None:
            results.extend(cached)
            continue

        params = {
            "latitude": lats,
            "longitude": lons,
            "hourly": ",".join(
                [
                    "temperature_2m",
                    "wind_speed_10m",
                    "wind_gusts_10m",
                    "rain",
                    "snowfall",
                    "weather_code",
                    "cloud_cover",
                    "visibility",
                ]
            ),
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "temperature_unit": "fahrenheit",
            "timezone": "UTC",
            "start_date": start_date,
            "end_date": end_date,
        }
        resp = requests.get(url, params=params, timeout=settings.API_TIMEOUT_SECONDS)
        resp.raise_for_status()
        payload = resp.json()

        # Open-Meteo returns a single dict when 1 coordinate is sent, or a list for >1
        chunk_list = payload if isinstance(payload, list) else [payload]
        if len(chunk_list) != len(chunk):
            raise WeatherServiceError(
                f"Open-Meteo returned {len(chunk_list)} items for {len(chunk)} coordinates."
            )
        cache.set(cache_key, chunk_list, timeout=900)
        results.extend(chunk_list)

    return results


def _extract_weather_at_time(
    forecast_item: dict[str, Any],
    target_dt: datetime,
) -> dict[str, Any]:
    """Extract normalized weather dictionary from an Open-Meteo item at `target_dt`."""
    hourly = forecast_item.get("hourly") or {}
    units = forecast_item.get("hourly_units") or {}
    raw_times = hourly.get("time") or []

    if not raw_times:
        return {"weather_available": False, "data_source": "unavailable"}

    times_dt = [_parse_iso_utc(t) for t in raw_times]

    wind_raw = _interpolate_hourly_series(times_dt, hourly.get("wind_speed_10m", []), target_dt)
    gust_raw = _interpolate_hourly_series(times_dt, hourly.get("wind_gusts_10m", []), target_dt)
    rain_raw = _interpolate_hourly_series(times_dt, hourly.get("rain", []), target_dt)
    snow_raw = _interpolate_hourly_series(times_dt, hourly.get("snowfall", []), target_dt)
    temp_raw = _interpolate_hourly_series(times_dt, hourly.get("temperature_2m", []), target_dt)
    cloud_raw = _interpolate_hourly_series(times_dt, hourly.get("cloud_cover", []), target_dt)
    vis_raw = _interpolate_hourly_series(times_dt, hourly.get("visibility", []), target_dt)
    wmo_raw = _nearest_hourly_value(times_dt, hourly.get("weather_code", []), target_dt)

    if wind_raw is None and rain_raw is None and snow_raw is None:
        return {
            "weather_available": False,
            "data_source": "unavailable",
            "wind_mph": None,
            "wind_gust_mph": None,
            "rain_in_hr": None,
            "snow_in_hr": None,
            "temp_f": None,
            "cloud_cover_pct": None,
            "visibility_miles": None,
            "condition": "Forecast Unavailable",
        }

    wind_mph = _convert_wind_to_mph(wind_raw, units.get("wind_speed_10m", "mp/h"))
    gust_mph = _convert_wind_to_mph(gust_raw, units.get("wind_gusts_10m", "mp/h"))
    rain_in_hr = _convert_precip_to_in_hr(rain_raw, units.get("rain", "inch"))
    snow_in_hr = _convert_precip_to_in_hr(snow_raw, units.get("snowfall", "cm"))
    temp_f = _convert_temp_to_f(temp_raw, units.get("temperature_2m", "°F"))
    vis_miles = round(vis_raw * METERS_TO_MILES, 1) if vis_raw is not None else None
    wmo_int = int(wmo_raw) if wmo_raw is not None else None

    return {
        "weather_available": True,
        "data_source": "live",
        "wind_mph": wind_mph,
        "wind_gust_mph": gust_mph,
        "rain_in_hr": max(0.0, rain_in_hr or 0.0),
        "snow_in_hr": max(0.0, snow_in_hr or 0.0),
        "temp_f": temp_f,
        "cloud_cover_pct": round(cloud_raw, 0) if cloud_raw is not None else None,
        "visibility_miles": vis_miles,
        "weather_code": wmo_int,
        "condition": WMO_CODES.get(wmo_int, "Clear / Variable") if wmo_int is not None else "Clear",
    }


def _mock_weather_at(lat: float, lon: float, target_dt: datetime) -> dict[str, Any]:
    """
    Deterministic meteorological simulation used ONLY when Open-Meteo fails
    and ENABLE_MOCK_FALLBACK=True.
    """
    hour_seed = target_dt.timestamp() / 3600.0
    wave = math.sin(lat * 0.45 + lon * 0.25 + hour_seed * 0.14)
    gust_wave = math.cos(lat * 0.7 - lon * 0.3 + hour_seed * 0.19)

    wind_mph = round(max(4.0, 18.0 + 14.0 * wave + 6.0 * gust_wave), 1)
    rain_in_hr = round(max(0.0, (wave - 0.35) * 0.35), 2) if lat < 42.0 else round(max(0.0, (wave - 0.5) * 0.22), 2)
    snow_in_hr = round(max(0.0, (gust_wave - 0.45) * 1.1), 2) if lat >= 41.5 else 0.0
    temp_f = round(58.0 - (lat - 30.0) * 1.1 + 8.0 * math.sin(hour_seed * 0.26), 1)

    condition = "Partly cloudy (Simulated)"
    if snow_in_hr >= 0.5:
        condition = "Snowfall (Simulated)"
    elif rain_in_hr >= 0.1:
        condition = "Rain showers (Simulated)"
    elif wind_mph >= 25:
        condition = "Windy (Simulated)"

    return {
        "weather_available": True,
        "data_source": "mock",
        "wind_mph": wind_mph,
        "wind_gust_mph": round(wind_mph * 1.25, 1),
        "rain_in_hr": rain_in_hr,
        "snow_in_hr": snow_in_hr,
        "temp_f": temp_f,
        "cloud_cover_pct": 45,
        "visibility_miles": 8.5,
        "weather_code": None,
        "condition": condition,
    }


def _select_heatmap_corridor_points(
    checkpoints: list[dict[str, Any]],
    geometry: list[list[float]],
    total_distance_miles: float,
    max_points: int = 16,
) -> list[dict[str, Any]]:
    """Select evenly spaced corridor points along a route for the 0-48h heatmap."""
    if len(checkpoints) >= 8:
        if len(checkpoints) <= max_points:
            return [
                {
                    "lat": cp["lat"],
                    "lon": cp["lon"],
                    "mile_marker": cp["mile_marker"],
                    "label": cp["label"],
                }
                for cp in checkpoints
            ]
        step = (len(checkpoints) - 1) / (max_points - 1)
        picked = [checkpoints[int(round(i * step))] for i in range(max_points - 1)]
        picked.append(checkpoints[-1])
        return [
            {
                "lat": cp["lat"],
                "lon": cp["lon"],
                "mile_marker": cp["mile_marker"],
                "label": cp["label"],
            }
            for cp in picked
        ]

    # Short routes with large checkpoint interval: sample 10 points from geometry
    count = min(10, len(geometry))
    points: list[dict[str, Any]] = []
    for i in range(count):
        g_idx = int(round(i * (len(geometry) - 1) / max(1, count - 1)))
        mile = round((i / max(1, count - 1)) * total_distance_miles, 1)
        points.append(
            {
                "lat": geometry[g_idx][0],
                "lon": geometry[g_idx][1],
                "mile_marker": mile,
                "label": f"Mile {mile:.0f}",
            }
        )
    return points


def enrich_routes_with_weather_and_heatmap(
    routes: list[dict[str, Any]],
    departure_dt: datetime,
    load_weight_lbs: float,
) -> tuple[list[dict[str, Any]], dict[str, Any], list[str]]:
    """
    Fetch time-aligned weather for every checkpoint across all routes AND
    build 0–48 hour corridor heatmap frames for each route.

    Returns (enriched_routes, heatmap_by_route_id, warnings).
    """
    if departure_dt.tzinfo is None:
        departure_dt = departure_dt.replace(tzinfo=timezone.utc)

    warnings: list[str] = []

    # Collect unique coordinates (rounded to 3 decimals to deduplicate nearby points)
    coord_index: dict[tuple[float, float], int] = {}
    unique_coords: list[tuple[float, float]] = []

    def register_coord(lat: float, lon: float) -> int:
        key = (round(lat, 3), round(lon, 3))
        if key not in coord_index:
            coord_index[key] = len(unique_coords)
            unique_coords.append(key)
        return coord_index[key]

    heatmap_points_by_route: dict[str, list[dict[str, Any]]] = {}
    all_arrival_dts: list[datetime] = [departure_dt, departure_dt + timedelta(hours=48)]

    for route in routes:
        for cp in route["checkpoints"]:
            cp["_coord_idx"] = register_coord(cp["lat"], cp["lon"])
            all_arrival_dts.append(_parse_iso_utc(cp["estimated_arrival"]))

        hm_pts = _select_heatmap_corridor_points(
            route["checkpoints"],
            route["geometry"],
            route["distance_miles"],
        )
        for pt in hm_pts:
            pt["_coord_idx"] = register_coord(pt["lat"], pt["lon"])
        heatmap_points_by_route[route["id"]] = hm_pts

    # Clamp query window to Open-Meteo's valid forecast range (now-2d .. now+15d)
    now_utc = datetime.now(timezone.utc)
    min_allowed = (now_utc - timedelta(days=2)).date()
    max_allowed = (now_utc + timedelta(days=15)).date()

    req_start = min(dt.date() for dt in all_arrival_dts)
    req_end = max(dt.date() for dt in all_arrival_dts)
    clamped_start = max(min_allowed, min(req_start, max_allowed))
    clamped_end = min(max_allowed, max(req_end, clamped_start))

    if req_start < min_allowed or req_end > max_allowed:
        warnings.append(
            "Requested travel window extends beyond Open-Meteo's 16-day forecast horizon; "
            "out-of-range checkpoints will show unavailable forecast status."
        )

    use_mock = False
    forecast_items: list[dict[str, Any]] = []
    try:
        forecast_items = _fetch_open_meteo_batch(
            unique_coords,
            clamped_start.isoformat(),
            clamped_end.isoformat(),
        )
    except (requests.RequestException, ValueError, WeatherServiceError) as exc:
        logger.warning("Open-Meteo batch fetch failed: %s", exc)
        if settings.ENABLE_MOCK_FALLBACK:
            use_mock = True
            warnings.append(
                f"Live weather API unavailable ({exc}); using simulated fallback weather data."
            )
        else:
            raise WeatherServiceError(f"Weather API unavailable: {exc}") from exc

    # 1. Enrich every checkpoint at its exact ETA
    unavailable_count = 0
    for route in routes:
        for cp in route["checkpoints"]:
            c_idx = cp.pop("_coord_idx")
            eta_dt = _parse_iso_utc(cp["estimated_arrival"])
            if use_mock:
                weather = _mock_weather_at(cp["lat"], cp["lon"], eta_dt)
            else:
                weather = _extract_weather_at_time(forecast_items[c_idx], eta_dt)

            if not weather.get("weather_available", False):
                unavailable_count += 1

            risk_res = calculate_checkpoint_risk(
                wind_mph=weather.get("wind_mph"),
                rain_in_hr=weather.get("rain_in_hr"),
                snow_in_hr=weather.get("snow_in_hr"),
                load_weight_lbs=load_weight_lbs,
                weather_available=weather.get("weather_available", False),
            )
            cp["weather"] = weather
            cp["risk"] = risk_res.to_dict()

    if unavailable_count > 0:
        warnings.append(
            f"Weather forecast data was unavailable for {unavailable_count} checkpoint(s) "
            f"at their scheduled arrival times."
        )

    # 2. Build 0..48h hourly corridor heatmap payload per route
    heatmap_by_route: dict[str, Any] = {}
    for route in routes:
        hm_pts = heatmap_points_by_route[route["id"]]
        hourly_frames: list[dict[str, Any]] = []

        for offset_hr in range(0, 49):
            frame_dt = departure_dt + timedelta(hours=offset_hr)
            # Estimate truck progress along route at `offset_hr`
            duration_hrs = max(0.01, route["duration_minutes"] / 60.0)
            truck_progress = min(1.0, max(0.0, offset_hr / duration_hrs))
            truck_mile = round(truck_progress * route["distance_miles"], 1)

            points_payload: list[dict[str, Any]] = []
            for pt in hm_pts:
                c_idx = pt["_coord_idx"]
                if use_mock:
                    w = _mock_weather_at(pt["lat"], pt["lon"], frame_dt)
                else:
                    w = _extract_weather_at_time(forecast_items[c_idx], frame_dt)

                r = calculate_checkpoint_risk(
                    wind_mph=w.get("wind_mph"),
                    rain_in_hr=w.get("rain_in_hr"),
                    snow_in_hr=w.get("snow_in_hr"),
                    load_weight_lbs=load_weight_lbs,
                    weather_available=w.get("weather_available", False),
                )
                points_payload.append(
                    {
                        "lat": pt["lat"],
                        "lon": pt["lon"],
                        "mile_marker": pt["mile_marker"],
                        "label": pt["label"],
                        "wind_mph": w.get("wind_mph"),
                        "rain_in_hr": w.get("rain_in_hr"),
                        "snow_in_hr": w.get("snow_in_hr"),
                        "temp_f": w.get("temp_f"),
                        "condition": w.get("condition"),
                        "weather_available": w.get("weather_available", False),
                        "risk_level": r.overall_risk,
                        "risk_score": r.risk_score,
                        "primary_hazard": r.primary_hazard,
                        "load_rule_applied": r.load_rule_applied,
                    }
                )

            hourly_frames.append(
                {
                    "hour_offset": offset_hr,
                    "timestamp": frame_dt.isoformat(),
                    "timestamp_display": frame_dt.strftime("%b %d, %H:%M UTC"),
                    "truck_mile": truck_mile,
                    "points": points_payload,
                }
            )

        heatmap_by_route[route["id"]] = {
            "route_id": route["id"],
            "route_name": route["name"],
            "hours": hourly_frames,
        }

    return routes, heatmap_by_route, warnings
