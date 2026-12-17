import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from agents.hotel_transport_agent import find_stay_and_transport
from schemas import Hotel, HotelTransportData

ROOT = Path(__file__).resolve().parent.parent
MOCK_HOTELS = ROOT / "data" / "mock_hotels.json"
HANDOFF = ROOT / "data" / "person3_handoff_example.json"


def _handoff(**overrides):
    data = json.loads(HANDOFF.read_text(encoding="utf-8"))
    data.update(overrides)
    return data


def test_mock_hotels_are_valid():
    mocks = json.loads(MOCK_HOTELS.read_text(encoding="utf-8"))
    assert len(mocks) >= 4
    for city, hotels in mocks.items():
        assert hotels, city
        for h in hotels:
            assert h["price_per_night_usd"] >= 0
            assert 0 <= h["rating"] <= 10
            assert h["category"] in {"budget", "mid", "luxury"}


def test_known_city_without_budget():
    data = find_stay_and_transport("Paris", nights=4)
    assert isinstance(data, HotelTransportData)
    assert data.nights == 4
    assert data.hotels and data.transport
    assert all(h.nights == 4 for h in data.hotels)
    assert data.grand_total_usd == pytest.approx(data.hotels_total_usd + data.transport_total_usd)
    assert data.within_budget is None
    assert data.needs_reallocation is False


def test_unknown_city_falls_back_to_estimate():
    data = find_stay_and_transport("Lisbon", nights=2)
    assert len(data.hotels) == 3
    assert data.grand_total_usd > 0


def test_budget_agent_handoff_is_consumed():
    handoff = _handoff()
    data = find_stay_and_transport("Paris", budget_handoff=handoff)
    # Person 2: 5 days -> max(days - 1, 1) = 4 nights
    assert data.nights == 4
    assert data.hotel_budget_usd == handoff["max_hotel_budget_total"]
    assert data.transport_budget_usd == handoff["max_transport_budget_total"]
    assert data.budget_status == handoff["budget_status"]
    assert all(h.total_usd <= handoff["max_hotel_budget_total"] for h in data.hotels)
    assert all(h.price_per_night_usd <= handoff["max_hotel_budget_per_night"] for h in data.hotels)
    assert data.within_budget is True
    assert data.needs_reallocation is False


def test_impossible_hotel_cap_flags_reallocation():
    data = find_stay_and_transport("Paris", budget_handoff=_handoff(max_hotel_budget_total=50.0,
                                                                  max_hotel_budget_per_night=12.5))
    assert data.needs_reallocation is True
    assert data.within_budget is False
    assert len(data.hotels) == 1  # cheapest kept so the result is still usable
    assert "reallocation" in " ".join(data.key_insights).lower()


def test_big_budget_fits():
    data = find_stay_and_transport("Cairo", nights=3, budget_usd=5000)
    assert data.within_budget is True


def test_bad_inputs_rejected():
    with pytest.raises(Exception):
        find_stay_and_transport("Paris", nights=0)
    with pytest.raises(Exception):
        find_stay_and_transport("Paris", nights=2, budget_usd=0)
    with pytest.raises(Exception):
        find_stay_and_transport("Paris", budget_usd=100, budget_handoff=_handoff())


def test_negative_price_rejected():
    with pytest.raises(ValidationError):
        Hotel(name="x", area="a", category="mid", price_per_night_usd=-1,
              rating=8, nights=2, total_usd=10)
