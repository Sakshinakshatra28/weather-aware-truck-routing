"""
Geocoding service using OpenStreetMap Nominatim API.

Supports direct "lat, lon" coordinate strings, caches successful lookups to
respect Nominatim's 1 req/sec rate limit, distinguishes invalid locations
(empty results -> GeocodingError) from external API failures (network/5xx ->
optional mock gazetteer fallback if ENABLE_MOCK_FALLBACK is enabled).
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from typing import Any

import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

COORD_PATTERN = re.compile(
    r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$"
)

# Used ONLY when Nominatim is unreachable/rate-limited and ENABLE_MOCK_FALLBACK=True
FALLBACK_GAZETTEER: dict[str, tuple[float, float, str]] = {
    "chicago": (41.8781, -87.6298, "Chicago, IL, USA (Fallback)"),
    "denver": (39.7392, -104.9903, "Denver, CO, USA (Fallback)"),
    "dallas": (32.7767, -96.7970, "Dallas, TX, USA (Fallback)"),
    "houston": (29.7604, -95.3698, "Houston, TX, USA (Fallback)"),
    "atlanta": (33.7490, -84.3880, "Atlanta, GA, USA (Fallback)"),
    "miami": (25.7617, -80.1918, "Miami, FL, USA (Fallback)"),
    "new york": (40.7128, -74.0060, "New York, NY, USA (Fallback)"),
    "los angeles": (34.0522, -118.2437, "Los Angeles, CA, USA (Fallback)"),
    "seattle": (47.6062, -122.3321, "Seattle, WA, USA (Fallback)"),
    "phoenix": (33.4484, -112.0740, "Phoenix, AZ, USA (Fallback)"),
    "salt lake city": (40.7608, -111.8910, "Salt Lake City, UT, USA (Fallback)"),
    "kansas city": (39.0997, -94.5786, "Kansas City, MO, USA (Fallback)"),
    "minneapolis": (44.9778, -93.2650, "Minneapolis, MN, USA (Fallback)"),
    "detroit": (42.3314, -83.0458, "Detroit, MI, USA (Fallback)"),
    "st. louis": (38.6270, -90.1994, "St. Louis, MO, USA (Fallback)"),
    "st louis": (38.6270, -90.1994, "St. Louis, MO, USA (Fallback)"),
    "memphis": (35.1495, -90.0490, "Memphis, TN, USA (Fallback)"),
    "nashville": (36.1627, -86.7816, "Nashville, TN, USA (Fallback)"),
    "indianapolis": (39.7684, -86.1581, "Indianapolis, IN, USA (Fallback)"),
    "columbus": (39.9612, -82.9988, "Columbus, OH, USA (Fallback)"),
    "omaha": (41.2565, -95.9345, "Omaha, NE, USA (Fallback)"),
    "cheyenne": (41.1400, -104.8202, "Cheyenne, WY, USA (Fallback)"),
    "des moines": (41.5868, -93.6250, "Des Moines, IA, USA (Fallback)"),
    "oklahoma city": (35.4676, -97.5164, "Oklahoma City, OK, USA (Fallback)"),
    "albuquerque": (35.0844, -106.6504, "Albuquerque, NM, USA (Fallback)"),
    "el paso": (31.7619, -106.4850, "El Paso, TX, USA (Fallback)"),
    "portland": (45.5152, -122.6784, "Portland, OR, USA (Fallback)"),
    "san francisco": (37.7749, -122.4194, "San Francisco, CA, USA (Fallback)"),
    "las vegas": (36.1699, -115.1398, "Las Vegas, NV, USA (Fallback)"),
    "charlotte": (35.2271, -80.8431, "Charlotte, NC, USA (Fallback)"),
    "pittsburgh": (40.4406, -79.9959, "Pittsburgh, PA, USA (Fallback)"),
    "buffalo": (42.8864, -78.8784, "Buffalo, NY, USA (Fallback)"),
    "boston": (42.3601, -71.0589, "Boston, MA, USA (Fallback)"),
    "philadelphia": (39.9526, -75.1652, "Philadelphia, PA, USA (Fallback)"),
    "baltimore": (39.2904, -76.6122, "Baltimore, MD, USA (Fallback)"),
    "louisville": (38.2527, -85.7585, "Louisville, KY, USA (Fallback)"),
    "milwaukee": (43.0389, -87.9065, "Milwaukee, WI, USA (Fallback)"),
}

_last_nominatim_call = 0.0


class GeocodingError(Exception):
    """Raised when a location cannot be resolved."""


@dataclass
class GeocodedLocation:
    query: str
    display_name: str
    lat: float
    lon: float
    data_source: str  # "live" | "coordinates" | "mock"

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "display_name": self.display_name,
            "lat": round(self.lat, 6),
            "lon": round(self.lon, 6),
            "data_source": self.data_source,
        }


def _match_fallback_gazetteer(query: str) -> GeocodedLocation | None:
    normalized = query.strip().lower()
    for city_key, (lat, lon, label) in FALLBACK_GAZETTEER.items():
        if normalized == city_key or normalized.startswith(f"{city_key},") or f" {city_key}" in f" {normalized}":
            return GeocodedLocation(
                query=query,
                display_name=label,
                lat=lat,
                lon=lon,
                data_source="mock",
            )
    return None


def geocode_location(location_query: str) -> GeocodedLocation:
    """
    Resolve an address/city string or "lat, lon" string into coordinates.

    Raises GeocodingError if the query is empty or cannot be matched.
    """
    global _last_nominatim_call

    cleaned = (location_query or "").strip()
    if len(cleaned) < 2:
        raise GeocodingError("Location must be at least 2 characters long.")

    # Direct coordinate input support: "41.8781, -87.6298"
    coord_match = COORD_PATTERN.match(cleaned)
    if coord_match:
        lat = float(coord_match.group(1))
        lon = float(coord_match.group(2))
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            raise GeocodingError(f"Coordinates out of valid range: {cleaned}")
        return GeocodedLocation(
            query=cleaned,
            display_name=f"{lat:.4f}, {lon:.4f}",
            lat=lat,
            lon=lon,
            data_source="coordinates",
        )

    cache_key = f"geocode:{cleaned.lower()}"
    cached = cache.get(cache_key)
    if cached is not None:
        return GeocodedLocation(**cached)

    # Respect Nominatim 1 req/sec guideline
    elapsed = time.monotonic() - _last_nominatim_call
    if elapsed < 1.05:
        time.sleep(1.05 - elapsed)

    url = f"{settings.NOMINATIM_BASE_URL}/search"
    params = {
        "q": cleaned,
        "format": "jsonv2",
        "limit": 1,
        "addressdetails": 1,
    }
    headers = {
        "User-Agent": settings.GEOCODING_USER_AGENT,
        "Accept": "application/json",
    }

    try:
        _last_nominatim_call = time.monotonic()
        resp = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=settings.API_TIMEOUT_SECONDS,
        )
        if resp.status_code == 429 or resp.status_code >= 500:
            raise requests.HTTPError(
                f"Nominatim returned HTTP {resp.status_code}", response=resp
            )
        resp.raise_for_status()
        results = resp.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("Geocoding API failure for '%s': %s", cleaned, exc)
        if settings.ENABLE_MOCK_FALLBACK:
            fallback = _match_fallback_gazetteer(cleaned)
            if fallback is not None:
                return fallback
        raise GeocodingError(
            f"Geocoding service temporarily unavailable for '{cleaned}' ({exc})."
        ) from exc

    if not results:
        raise GeocodingError(
            f"Location '{cleaned}' could not be found. Try a city and state (e.g., 'Chicago, IL')."
        )

    top = results[0]
    result = GeocodedLocation(
        query=cleaned,
        display_name=top.get("display_name", cleaned),
        lat=float(top["lat"]),
        lon=float(top["lon"]),
        data_source="live",
    )
    cache.set(cache_key, result.to_dict(), timeout=3600)
    return result
