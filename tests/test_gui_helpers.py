"""Unit tests for the pure GUI helpers, map resolution logic and PDF generation."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

from gui.geo import GeocodeNetworkError, resolve_points  # noqa: E402
from gui.helpers import build_itinerary, friendly_error, parse_latlon, parse_prefs, validate_inputs  # noqa: E402
from gui.pdf_report import build_pdf  # noqa: E402

ATTS = [
    {"name": "A", "location": "Area 1", "duration_hours": 2, "estimated_cost_usd": 10},
    {"name": "B", "location": "Area 1", "duration_hours": 3, "estimated_cost_usd": 0},
    {"name": "C", "location": "Area 2", "duration_hours": 4, "estimated_cost_usd": 20},
    {"name": "D", "location": "Area 3", "duration_hours": 1, "estimated_cost_usd": 5},
    {"name": "E", "location": "Area 4", "duration_hours": 2, "estimated_cost_usd": 7},
]


def test_validation():
    assert validate_inputs("Paris", 1800, 5, [])[0] == []
    assert validate_inputs("", 1800, 5, [])[0]
    assert validate_inputs("12345", 1800, 5, [])[0]
    assert validate_inputs("Paris", 0, 5, [])[0]
    assert validate_inputs("Paris", 1800, 0, [])[0]
    assert validate_inputs("Paris", 1800, 31, [])[0]
    assert validate_inputs("Paris", 50, 5, [])[1]  # low-budget warning
    assert validate_inputs("Paris", 1800, 5, ["budget", "luxury"])[1]
    assert validate_inputs("Paris<script>", 1800, 5, [])[0]


def test_parse_prefs_dedupes():
    assert parse_prefs(["food"], "Food, backpacker;  ") == ["food", "backpacker"]


def test_parse_latlon_never_guesses():
    assert parse_latlon("48.858,2.294") == (48.858, 2.294)
    assert parse_latlon("7th arr.") is None
    assert parse_latlon("999,999") is None
    assert parse_latlon(None) is None


@pytest.mark.parametrize("days", [1, 2, 3, 5, 9])
def test_itinerary_uses_every_attraction_once(days):
    plan = build_itinerary(ATTS, days)
    assert len(plan) == days
    names = [s["name"] for d in plan for s in d["stops"]]
    assert sorted(names) == sorted(a["name"] for a in ATTS)  # nothing lost, nothing invented
    assert all(d["stops"] for d in plan[: min(days, len(ATTS))])
    if days > len(ATTS):
        assert not plan[-1]["stops"]
    assert round(sum(d["cost_usd"] for d in plan), 2) == 42


def test_itinerary_empty():
    assert build_itinerary([], 3) == [{"day": i, "stops": [], "hours": 0.0, "cost_usd": 0.0} for i in (1, 2, 3)]


def test_friendly_error():
    class E(Exception):
        stderr = "Traceback...\nagents.destination_agent.DestinationResearchError: Could not research 'X': No attractions found"
    assert "could not find data" in friendly_error(E())
    class N(Exception):
        stderr = "NameResolutionError: Failed to resolve"
    assert "internet" in friendly_error(N())


def fake_geocoder(table):
    def g(q):
        for k, v in table.items():
            if q.startswith(k):
                return v
        return None
    return g


def test_resolve_points_accepts_verified_and_rejects_far_results():
    table = {"Paris, France": (48.857, 2.352), "Eiffel Tower, Paris": (48.858, 2.294), "Louvre, Paris": (48.861, 2.336),
             "Wrong, Paris": (40.7, -74.0)}  # same name in New York -> must be rejected
    atts = [{"name": "Eiffel Tower", "location": "7th arr."}, {"name": "Louvre", "location": "1st arr."}, {"name": "Wrong", "location": "nowhere"}]
    out = resolve_points("Paris", "France", atts, None, geocoder=fake_geocoder(table))
    assert [p["name"] for p in out["points"]] == ["Eiffel Tower", "Louvre"]
    assert out["unresolved"] == ["Wrong"]


def test_resolve_points_ignores_duplicate_city_centre_coordinates():
    # The Wikipedia fallback gives every attraction the city-centre lat,lon: not a real position.
    atts = [{"name": "X", "location": "48.857,2.352"}, {"name": "Y", "location": "48.857,2.352"}]
    out = resolve_points("Paris", "France", atts, None, geocoder=fake_geocoder({"Paris, France": (48.857, 2.352)}))
    assert out["points"] == [] and out["unresolved"] == ["X", "Y"]


def test_resolve_points_uses_unique_backend_coordinates_even_when_offline():
    def offline(q):
        raise GeocodeNetworkError("offline")
    atts = [{"name": "X", "location": "48.858,2.294"}, {"name": "Y", "location": "Louvre area"}]
    out = resolve_points("Paris", "France", atts, None, geocoder=offline)
    assert [p["name"] for p in out["points"]] == ["X"]
    assert out["unresolved"] == ["Y"] and out["error"]


def test_pdf_handles_missing_fields_and_unicode():
    result = {"destination": {"city": "Istanbul", "country": "Türkiye", "currency": "TRY",
                              "attractions": [{"name": "Topkapı Palace", "description": "Ottoman <palace> & museum", "estimated_cost_usd": 20}],
                              "activities": [], "weather": {}, "key_insights": []},
              "budget": {}, "hotel_transport": {}}
    pdf = build_pdf(result, {"city": "Istanbul", "days": 3, "total_budget_usd": 900, "preferences": []})
    assert pdf.startswith(b"%PDF") and len(pdf) > 2000
    assert build_pdf({}, {"city": "X", "days": 1, "total_budget_usd": 100}).startswith(b"%PDF")
