"""Pure helper functions (no Streamlit, no backend calls) so they are unit-testable."""
from __future__ import annotations

import html
import math
import re
from typing import Any

CURRENCY_NOTE = (
    "All costs are in US dollars (USD) per traveller, exactly as the backend calculates them. "
    "The local currency is shown for reference only - no exchange-rate conversion is applied."
)

PREFERENCE_OPTIONS = ["budget", "sightseeing", "museums", "food", "history", "luxury"]


def esc(value: Any) -> str:
    """HTML-escape any value (backend/Wikipedia text is never trusted)."""
    return html.escape("" if value is None else str(value))


def usd(value: Any, decimals: int = 0) -> str:
    try:
        return f"${float(value):,.{decimals}f} USD"
    except (TypeError, ValueError):
        return "n/a"


def usd_short(value: Any, decimals: int = 0) -> str:
    try:
        return f"${float(value):,.{decimals}f}"
    except (TypeError, ValueError):
        return "n/a"


def get(d: Any, *keys: str, default: Any = None) -> Any:
    """Safe nested lookup: get(result, 'budget', 'handoff', 'days')."""
    cur = d
    for k in keys:
        if isinstance(cur, dict) and k in cur and cur[k] is not None:
            cur = cur[k]
        else:
            return default
    return cur


# --------------------------------------------------------------------------- validation
def validate_inputs(city: str, budget: float, days: int, prefs: list[str]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    city = (city or "").strip()
    if not city:
        errors.append("Please enter a destination city.")
    elif len(city) > 60:
        errors.append("The city name is too long (max 60 characters).")
    elif not re.search(r"[^\W\d_]", city, re.UNICODE):
        errors.append("The city name must contain letters.")
    elif re.search(r"[<>{}\[\]\\|;`$]", city):
        errors.append("The city name contains unsupported characters.")
    try:
        b = float(budget)
        if not math.isfinite(b) or b <= 0:
            errors.append("The budget must be greater than 0 USD.")
        elif b < 100:
            warnings.append("A budget below $100 USD is unlikely to cover a trip.")
    except (TypeError, ValueError):
        errors.append("The budget must be a number.")
    try:
        d = int(days)
        if d < 1 or d > 30:
            errors.append("The number of days must be between 1 and 30.")
    except (TypeError, ValueError):
        errors.append("The number of days must be a whole number.")
    low = {p.lower() for p in prefs}
    if "budget" in low and "luxury" in low:
        warnings.append("'budget' and 'luxury' conflict - the Budget Agent will apply both adjustments.")
    return errors, warnings


def parse_prefs(selected: list[str], extra: str) -> list[str]:
    out = [p.strip() for p in selected if p and p.strip()]
    for part in re.split(r"[,;\n]", extra or ""):
        part = part.strip()[:40]
        if part and part.lower() not in {p.lower() for p in out}:
            out.append(part)
    return out


def friendly_error(exc: BaseException) -> str:
    """Turn the adapters' CalledProcessError (stderr of the sub-process) into a readable message."""
    stderr = getattr(exc, "stderr", None)
    text = (stderr or str(exc) or "").strip()
    last = text.splitlines()[-1] if text else type(exc).__name__
    low = text.lower()
    if "could not research" in low or "no attractions found" in low:
        return ("The Destination Agent could not find data for this city. Check the spelling, "
                "or try a city with curated data (Paris, Cairo, London, Rome, Tokyo, Istanbul, "
                "Dubai, Barcelona, New York).")
    if any(s in low for s in ("nameresolutionerror", "connectionerror", "max retries", "timed out", "timeout")):
        return ("The backend needed the internet for this city (weather / places lookup) but could "
                "not connect. Check your connection or try a curated city.")
    if "no hotels found" in low:
        return "The Hotel & Transport Agent has no hotel data for this city."
    if "validationerror" in low or "valid" in low and "budget" in low:
        return f"The Budget Agent rejected the inputs: {last[:200]}"
    return f"The trip planner reported an error: {last[:300]}"


# --------------------------------------------------------------------------- geo helpers
_LATLON = re.compile(r"^\s*(-?\d{1,2}(?:\.\d+)?)\s*[,;]\s*(-?\d{1,3}(?:\.\d+)?)\s*$")


def parse_latlon(location: Any) -> tuple[float, float] | None:
    """Only accepts a literal 'lat,lon' string. Area names return None (never guessed)."""
    if not isinstance(location, str):
        return None
    m = _LATLON.match(location)
    if not m:
        return None
    lat, lon = float(m.group(1)), float(m.group(2))
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        return lat, lon
    return None


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    r = 6371.0088
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dphi = p2 - p1
    dl = math.radians(b[1] - a[1])
    h = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


# --------------------------------------------------------------------------- itinerary
def build_itinerary(attractions: list[dict], days: int) -> list[dict]:
    """Spread the backend's attractions over the trip days.

    Only re-arranges what the backend returned: attractions in the same area are kept
    together and the visit hours are balanced between days. Nothing is invented.
    Returns [{day, stops:[attraction dicts], hours, cost_usd}] with one entry per day.
    """
    days = max(int(days), 1)
    items = [a for a in (attractions or []) if isinstance(a, dict) and a.get("name")]
    plan = [{"day": i + 1, "stops": [], "hours": 0.0, "cost_usd": 0.0} for i in range(days)]
    if not items:
        return plan

    n_used = min(days, len(items))
    groups: dict[str, list[int]] = {}
    for idx, a in enumerate(items):
        groups.setdefault(str(a.get("location") or f"#{idx}").strip().lower(), []).append(idx)
    units = list(groups.values()) if len(groups) >= n_used else [[i] for i in range(len(items))]

    def hours(unit): return sum(float(items[i].get("duration_hours") or 0) for i in unit)

    loads = [0.0] * n_used
    counts = [0] * n_used
    assigned: list[list[int]] = [[] for _ in range(n_used)]
    for unit in sorted(units, key=lambda u: (-hours(u), u[0])):
        d = min(range(n_used), key=lambda i: (loads[i], counts[i], i))
        assigned[d].extend(unit)
        loads[d] += hours(unit)
        counts[d] += 1
    # Day 1 = the day containing the top-ranked attraction, and so on.
    order = sorted(range(n_used), key=lambda d: min(assigned[d]))
    for new_idx, d in enumerate(order):
        stops = [items[i] for i in sorted(assigned[d])]
        plan[new_idx]["stops"] = stops
        plan[new_idx]["hours"] = round(sum(float(s.get("duration_hours") or 0) for s in stops), 2)
        plan[new_idx]["cost_usd"] = round(sum(float(s.get("estimated_cost_usd") or 0) for s in stops), 2)
    return plan
