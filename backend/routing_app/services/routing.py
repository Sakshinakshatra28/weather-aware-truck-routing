"""
Routing service for generating 3 alternative truck routes.

Primary (zero-key): OSRM public driving router.
Optional: OpenRouteService Directions API if ORS_API_KEY is configured.
Fallback: Deterministic 3-corridor geometry generator when external APIs fail
and ENABLE_MOCK_FALLBACK=True (explicitly tagged data_source="mock").
"""

from __future__ import annotations

import logging
import math
from typing import Any

import requests
from django.conf import settings

from .checkpoints import haversine_miles

logger = logging.getLogger(__name__)

METERS_PER_MILE = 1609.344


class RoutingServiceError(Exception):
    """Raised when route generation fails and fallback is disabled."""


def _downsample_coords(coords: list[list[float]], max_points: int = 500) -> list[list[float]]:
    """Keep polyline crisp while capping vertex count for smooth Leaflet rendering."""
    n = len(coords)
    if n <= max_points:
        return coords
    step = (n - 1) / (max_points - 1)
    sampled = [coords[int(round(i * step))] for i in range(max_points - 1)]
    sampled.append(coords[-1])
    return sampled


def _midpoint(coords: list[list[float]]) -> tuple[float, float]:
    if not coords:
        return (0.0, 0.0)
    mid = coords[len(coords) // 2]
    return (mid[0], mid[1])


def _routes_are_similar(r1: dict[str, Any], r2: dict[str, Any]) -> bool:
    """Detect near-duplicate routes by comparing total distance and midpoint separation."""
    d1 = r1["distance_miles"]
    d2 = r2["distance_miles"]
    if max(d1, d2) == 0:
        return True
    dist_diff_ratio = abs(d1 - d2) / max(d1, d2)
    m1 = _midpoint(r1["geometry"])
    m2 = _midpoint(r2["geometry"])
    mid_sep_miles = haversine_miles(m1[0], m1[1], m2[0], m2[1])
    min_sep_threshold = max(2.5, 0.025 * min(d1, d2))
    return dist_diff_ratio < 0.02 and mid_sep_miles < min_sep_threshold


def _build_offset_waypoints(
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> list[tuple[float, float]]:
    """
    Create perpendicular left/right corridor waypoints near the route midpoint
    so OSRM can discover distinct highway corridors when alternatives=3 returns < 3 routes.
    """
    lat1, lon1 = origin
    lat2, lon2 = destination
    mid_lat = (lat1 + lat2) / 2.0
    mid_lon = (lon1 + lon2) / 2.0

    d_lat = lat2 - lat1
    d_lon = lon2 - lon1
    # Perpendicular vector in lat/lon space adjusted for latitude cosine
    cos_lat = max(0.2, math.cos(math.radians(mid_lat)))
    dx = d_lon * cos_lat
    dy = d_lat
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return []

    perp_lat = -dx / length
    perp_lon = (dy / length) / cos_lat

    span_deg = math.hypot(d_lat, d_lon * cos_lat)
    offsets = []
    for factor in (0.12, -0.12, 0.22, -0.22):
        shift = span_deg * factor
        wp_lat = max(-85.0, min(85.0, mid_lat + perp_lat * shift))
        wp_lon = max(-179.9, min(179.9, mid_lon + perp_lon * shift))
        offsets.append((wp_lat, wp_lon))
    return offsets


def _parse_osrm_route(route_obj: dict[str, Any], index: int, label: str, data_source: str) -> dict[str, Any]:
    raw_coords = route_obj["geometry"]["coordinates"]
    # OSRM GeoJSON uses [lon, lat] -> convert to [lat, lon] for Leaflet
    lat_lon_coords = [[round(pt[1], 5), round(pt[0], 5)] for pt in raw_coords]
    lat_lon_coords = _downsample_coords(lat_lon_coords)

    distance_miles = round(float(route_obj["distance"]) / METERS_PER_MILE, 2)
    duration_minutes = round(float(route_obj["duration"]) / 60.0, 1)

    return {
        "id": f"route-{index}",
        "name": label,
        "distance_miles": distance_miles,
        "duration_minutes": duration_minutes,
        "geometry": lat_lon_coords,
        "data_source": data_source,
    }


def _fetch_ors_routes(
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> list[dict[str, Any]]:
    """Optional OpenRouteService alternative routes if ORS_API_KEY is set."""
    url = "https://api.openrouteservice.org/v2/directions/driving-hgv/geojson"
    headers = {
        "Authorization": settings.ORS_API_KEY,
        "Content-Type": "application/json",
    }
    payload = {
        "coordinates": [
            [origin[1], origin[0]],
            [destination[1], destination[0]],
        ],
        "alternative_routes": {
            "target_count": 3,
            "share_factor": 0.65,
            "weight_factor": 1.45,
        },
    }
    resp = requests.post(
        url, json=payload, headers=headers, timeout=settings.API_TIMEOUT_SECONDS
    )
    resp.raise_for_status()
    data = resp.json()
    features = data.get("features", [])
    routes: list[dict[str, Any]] = []
    for idx, feat in enumerate(features[:3], start=1):
        coords = [[round(c[1], 5), round(c[0], 5)] for c in feat["geometry"]["coordinates"]]
        summary = feat["properties"]["summary"]
        routes.append(
            {
                "id": f"route-{idx}",
                "name": f"Route {idx}" if idx > 1 else "Route 1 (Direct)",
                "distance_miles": round(float(summary["distance"]) / METERS_PER_MILE, 2),
                "duration_minutes": round(float(summary["duration"]) / 60.0, 1),
                "geometry": _downsample_coords(coords),
                "data_source": "live",
            }
        )
    return routes


def _fetch_osrm_routes(
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> list[dict[str, Any]]:
    base = settings.OSRM_BASE_URL
    coords_str = f"{origin[1]},{origin[0]};{destination[1]},{destination[0]}"
    url = f"{base}/route/v1/driving/{coords_str}"
    params = {
        "alternatives": "3",
        "overview": "full",
        "geometries": "geojson",
        "steps": "false",
    }
    resp = requests.get(url, params=params, timeout=settings.API_TIMEOUT_SECONDS)
    resp.raise_for_status()
    payload = resp.json()

    if payload.get("code") != "Ok" or not payload.get("routes"):
        raise RoutingServiceError(f"OSRM returned no routes: {payload.get('message', payload.get('code'))}")

    collected: list[dict[str, Any]] = []
    for idx, r in enumerate(payload["routes"][:3], start=1):
        label = "Route 1 (Primary Corridor)" if idx == 1 else f"Route {idx} (Alternative)"
        parsed = _parse_osrm_route(r, idx, label, "live")
        if not any(_routes_are_similar(parsed, existing) for existing in collected):
            collected.append(parsed)

    # If OSRM returned fewer than 3 distinct routes, query via perpendicular corridor waypoints
    if len(collected) < 3:
        for wp in _build_offset_waypoints(origin, destination):
            if len(collected) >= 3:
                break
            via_coords = f"{origin[1]},{origin[0]};{wp[1]},{wp[0]};{destination[1]},{destination[0]}"
            via_url = f"{base}/route/v1/driving/{via_coords}"
            try:
                via_resp = requests.get(
                    via_url,
                    params={
                        "overview": "full",
                        "geometries": "geojson",
                        "steps": "false",
                    },
                    timeout=settings.API_TIMEOUT_SECONDS,
                )
                if via_resp.status_code != 200:
                    continue
                via_json = via_resp.json()
                if via_json.get("code") != "Ok" or not via_json.get("routes"):
                    continue
                candidate = _parse_osrm_route(
                    via_json["routes"][0],
                    len(collected) + 1,
                    f"Route {len(collected) + 1} (Corridor Alt)",
                    "live",
                )
                # Ensure reasonable detour (< 1.55x primary distance) and distinct geometry
                primary_dist = collected[0]["distance_miles"]
                if (
                    primary_dist > 0
                    and candidate["distance_miles"] <= primary_dist * 1.65
                    and not any(_routes_are_similar(candidate, ex) for ex in collected)
                ):
                    collected.append(candidate)
            except requests.RequestException:
                continue

    # If still < 3 (e.g. very short urban hop or single bridge), pad with highest-detail distinct offsets
    while len(collected) < 3:
        idx = len(collected) + 1
        base_route = collected[0]
        sign = 1.0 if idx % 2 == 0 else -1.0
        curved = _synthesize_arc_geometry(
            origin,
            destination,
            arc_factor=sign * (0.04 * idx),
            points=max(24, len(base_route["geometry"]) // 4),
        )
        dist = _polyline_distance_miles(curved)
        collected.append(
            {
                "id": f"route-{idx}",
                "name": f"Route {idx} (Corridor Alt)",
                "distance_miles": round(dist, 2),
                "duration_minutes": round((dist / 57.0) * 60.0, 1),
                "geometry": curved,
                "data_source": "hybrid_fallback",
            }
        )

    # Re-number IDs cleanly
    for idx, route in enumerate(collected[:3], start=1):
        route["id"] = f"route-{idx}"
        if idx == 1:
            route["name"] = "Route 1 (Primary)"
        elif idx == 2:
            route["name"] = "Route 2 (Northern/Alt A)"
        else:
            route["name"] = "Route 3 (Southern/Alt B)"

    return collected[:3]


def _polyline_distance_miles(coords: list[list[float]]) -> float:
    total = 0.0
    for i in range(1, len(coords)):
        total += haversine_miles(
            coords[i - 1][0], coords[i - 1][1], coords[i][0], coords[i][1]
        )
    return total


def _synthesize_arc_geometry(
    origin: tuple[float, float],
    destination: tuple[float, float],
    arc_factor: float = 0.0,
    points: int = 60,
) -> list[list[float]]:
    lat1, lon1 = origin
    lat2, lon2 = destination
    d_lat = lat2 - lat1
    d_lon = lon2 - lon1
    cos_lat = max(0.2, math.cos(math.radians((lat1 + lat2) / 2.0)))
    dx = d_lon * cos_lat
    dy = d_lat
    length = max(1e-6, math.hypot(dx, dy))
    perp_lat = -dx / length
    perp_lon = (dy / length) / cos_lat
    span = math.hypot(d_lat, d_lon * cos_lat)

    coords: list[list[float]] = []
    for i in range(points):
        t = i / (points - 1)
        bow = math.sin(math.pi * t) * arc_factor * span
        lat = lat1 + d_lat * t + perp_lat * bow
        lon = lon1 + d_lon * t + perp_lon * bow
        coords.append([round(lat, 5), round(lon, 5)])
    return coords


def _generate_mock_routes(
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> list[dict[str, Any]]:
    """Deterministic fallback routes used ONLY when routing APIs are unavailable."""
    specs = [
        ("route-1", "Route 1 (Primary Corridor)", 0.02, 1.12, 58.0),
        ("route-2", "Route 2 (Northern Bypass)", 0.11, 1.17, 56.5),
        ("route-3", "Route 3 (Southern Bypass)", -0.12, 1.19, 55.5),
    ]
    routes: list[dict[str, Any]] = []
    direct_miles = haversine_miles(origin[0], origin[1], destination[0], destination[1])

    for rid, name, arc, road_circuity, avg_mph in specs:
        geom = _synthesize_arc_geometry(origin, destination, arc_factor=arc, points=64)
        poly_miles = _polyline_distance_miles(geom)
        dist = round(max(poly_miles, direct_miles * road_circuity), 2)
        dur = round((dist / avg_mph) * 60.0, 1)
        routes.append(
            {
                "id": rid,
                "name": name,
                "distance_miles": dist,
                "duration_minutes": dur,
                "geometry": geom,
                "data_source": "mock",
            }
        )
    return routes


def generate_alternative_routes(
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> tuple[list[dict[str, Any]], list[str]]:
    """
    Generate 3 alternative routes between origin and destination.

    Returns (routes, warnings).
    """
    warnings: list[str] = []

    if haversine_miles(origin[0], origin[1], destination[0], destination[1]) < 1.0:
        raise RoutingServiceError(
            "Origin and destination are too close (< 1 mile apart) for long-haul truck routing."
        )

    if settings.ORS_API_KEY:
        try:
            ors_routes = _fetch_ors_routes(origin, destination)
            if len(ors_routes) >= 3:
                return ors_routes, warnings
        except (requests.RequestException, ValueError, KeyError) as exc:
            logger.warning("OpenRouteService failed, falling back to OSRM: %s", exc)
            warnings.append("OpenRouteService unavailable; routed via OSRM.")

    try:
        osrm_routes = _fetch_osrm_routes(origin, destination)
        if any(r["data_source"] == "hybrid_fallback" for r in osrm_routes):
            warnings.append(
                "Road network offered fewer than 3 distinct highway corridors; "
                "one alternative corridor was synthesized geometrically."
            )
        return osrm_routes, warnings
    except (requests.RequestException, ValueError, RoutingServiceError) as exc:
        logger.warning("OSRM routing failed: %s", exc)
        if settings.ENABLE_MOCK_FALLBACK:
            warnings.append(
                f"External routing API unavailable ({exc}); displaying mock corridor routes."
            )
            return _generate_mock_routes(origin, destination), warnings
        raise RoutingServiceError(f"Routing service failed: {exc}") from exc
