import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from schemas import DestinationData, Attraction

MOCK = Path(__file__).resolve().parent.parent / "data" / "mock_destinations.json"


def test_all_mocks_are_valid():
    mocks = json.loads(MOCK.read_text(encoding="utf-8"))
    assert len(mocks) >= 4
    for city, d in mocks.items():
        obj = DestinationData.model_validate(d)
        assert all(a.estimated_cost_usd >= 0 for a in obj.attractions), city


def test_negative_cost_rejected():
    with pytest.raises(ValidationError):
        Attraction(name="x", category="museum", description="d", estimated_cost_usd=-1, duration_hours=1, location="l")
