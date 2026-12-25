"""End-to-end GUI tests: run app.py headlessly against the REAL backend (no mocks for plan_trip)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402


def run(city="Paris", budget=1800.0, days=5, prefs=("sightseeing", "food")):
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    at.sidebar.text_input[0].set_value(city)
    at.sidebar.number_input[0].set_value(budget)
    at.sidebar.number_input[1].set_value(days)
    at.sidebar.multiselect[0].set_value(list(prefs))
    at.sidebar.button[0].click()
    return at.run()


@pytest.mark.parametrize("city,budget,days", [("Paris", 1800.0, 5), ("Cairo", 900.0, 4), ("London", 2000.0, 5)])
def test_curated_cities_render(city, budget, days):
    at = run(city, budget, days)
    assert not at.exception, [e.value for e in at.exception]
    trip = at.session_state["trip"]
    res = trip["result"]
    assert set(res) == {"destination", "budget", "hotel_transport"}
    assert len(at.tabs) == 6
    assert trip["pdf"] and trip["pdf"].startswith(b"%PDF")
    # budget numbers shown must equal the backend's numbers
    allocs = res["budget"]["allocations"]
    assert abs(sum(a["amount_usd"] for a in allocs) - budget) < 0.01
    page = " ".join(m.value for m in at.markdown)
    assert f"${budget:,.0f} USD" in page


def test_validation_blocks_bad_input():
    at = run(city="   ", budget=1800.0, days=5)
    assert not at.exception
    assert any("destination city" in e.value for e in at.error)
    assert "trip" not in at.session_state


def test_zero_budget_blocked():
    at = run(budget=0.0)
    assert any("greater than 0" in e.value for e in at.error)


def test_unsupported_city_shows_friendly_error_not_crash():
    at = run(city="Zzyzxville Nowhere")
    assert not at.exception
    assert at.error, "expected a friendly error message"
