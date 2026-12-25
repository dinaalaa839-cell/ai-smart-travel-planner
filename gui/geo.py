"""Map helpers: turn the backend's attraction locations into verified map points.

Rules (no invented coordinates):
  * a literal "lat,lon" from the backend is used only if it is specific to that attraction
    (the Wikipedia fallback gives every attraction the *city-centre* coordinates, so
    duplicated coordinates are treated as not specific);
  * otherwise the attraction is geocoded with OpenStreetMap Nominatim, first by name, then by
    area name, and accepted only if it lies within MAX_KM of the geocoded city centre;
  * anything that cannot be resolved is reported as unresolved - never guessed.
Network failures never raise out of resolve_points().
"""
from __future__ import annotations

import time
from typing import Callable

import requests

from gui.helpers import haversine_km, parse_latlon

NOMINATIM = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "AI-Smart-Travel-Planner-University-Project/1.0 (student project)"
MAX_KM = 60.0
_last_call = 0.0


class GeocodeNetworkError(Exception):
    """Raised when the geocoding service cannot be reached (not cached by Streamlit)."""


def geocode(query: str, timeout: float = 8.0) -> tuple[float, float] | None:
    """Return (lat, lon) or None if the place is unknown. Raises GeocodeNetworkError on I/O failure."""
    global _last_call
    wait = 1.05 - (time.time() - _last_call)  # Nominatim usage policy: max 1 request/second
    if wait > 0:
        time.sleep(wait)
    try:
        resp = requests.get(
            NOMINATIM,
            params={"q": query, "format": "jsonv2", "limit": 1},
            headers={"User-Agent": USER_AGENT, "Accept-Language": "en"},
            timeout=timeout,
        )
        _last_call = time.time()
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        _last_call = time.time()
        raise GeocodeNetworkError(str(exc)) from exc
    if not data:
        return None
    try:
        return float(data[0]["lat"]), float(data[0]["lon"])
    except (KeyError, TypeError, ValueError):
        return None


def resolve_points(
    city: str,
    country: str,
    attractions: list[dict],
    hotel_area: str | None = None,
    geocoder: Callable[[str], tuple[float, float] | None] = geocode,
) -> dict:
    """Resolve the city centre, attraction points and (optionally) the recommended hotel's area.

    Returns {"center": (lat,lon)|None, "points": [...], "unresolved": [names], "hotel": {...}|None,
             "error": str|None}. Each point: {name, lat, lon, source, index}.
    """
    out = {"center": None, "points": [], "unresolved": [], "hotel": None, "error": None}
    try:
        out["center"] = geocoder(f"{city}, {country}") or geocoder(city)
    except GeocodeNetworkError as exc:
        out["error"] = f"Geocoding service unreachable ({exc.__class__.__name__}). Map points unavailable."
        out["unresolved"] = [a.get("name", "?") for a in attractions]
        # backend-provided specific coordinates still work offline
        _use_backend_coords(attractions, out)
        return out
    center = out["center"]

    # Backend 'lat,lon' values that are unique per attraction are genuine point coordinates.
    backend = [parse_latlon(a.get("location")) for a in attractions]
    dupes = {c for c in backend if c is not None and backend.count(c) > 1}

    network_failed = False
    for idx, a in enumerate(attractions):
        name = a.get("name") or "Attraction"
        coords = backend[idx]
        if coords is not None and coords not in dupes:
            out["points"].append({"name": name, "lat": coords[0], "lon": coords[1],
                                  "source": "coordinates from the Destination Agent", "index": idx})
            continue
        if network_failed:
            out["unresolved"].append(name)
            continue
        found = None
        queries = [f"{name}, {city}"]
        area = a.get("location")
        if isinstance(area, str) and area.strip() and parse_latlon(area) is None:
            queries.append(f"{area}, {city}, {country}")
        for qi, q in enumerate(queries):
            try:
                res = geocoder(q)
            except GeocodeNetworkError:
                network_failed = True
                break
            if res is None:
                continue
            if center is not None and haversine_km(center, res) > MAX_KM:
                continue  # wrong place with the same name elsewhere in the world
            found = (res, "geocoded from attraction name" if qi == 0 else f"geocoded from area name '{area}' (approximate)")
            break
        if found:
            out["points"].append({"name": name, "lat": found[0][0], "lon": found[0][1],
                                  "source": found[1], "index": idx})
        else:
            out["unresolved"].append(name)
    if network_failed and not out["error"]:
        out["error"] = "The geocoding service became unreachable; some attractions could not be placed."

    if hotel_area and not network_failed:
        try:
            res = geocoder(f"{hotel_area}, {city}, {country}")
            if res and (center is None or haversine_km(center, res) <= MAX_KM):
                out["hotel"] = {"lat": res[0], "lon": res[1], "area": hotel_area}
        except GeocodeNetworkError:
            pass
    return out


def _use_backend_coords(attractions: list[dict], out: dict) -> None:
    backend = [parse_latlon(a.get("location")) for a in attractions]
    for idx, (a, c) in enumerate(zip(attractions, backend)):
        if c is not None and backend.count(c) == 1:
            out["points"].append({"name": a.get("name", "Attraction"), "lat": c[0], "lon": c[1],
                                  "source": "coordinates from the Destination Agent", "index": idx})
            if a.get("name") in out["unresolved"]:
                out["unresolved"].remove(a.get("name"))
