import pytest

from agents import destination_agent as da
from tools import http, weather, places

GEO = {"results": [{"name": "Paris", "country": "France", "country_code": "FR", "latitude": 48.85, "longitude": 2.35}]}
FORECAST = {"daily": {"temperature_2m_max": [14] * 7, "temperature_2m_min": [6] * 7, "weathercode": [3] * 7}}
WIKI = {"query": {"pages": {
    "1": {"index": 1, "title": "Eiffel Tower", "extract": "A wrought-iron lattice tower."},
    "2": {"index": 2, "title": "Louvre Museum", "extract": "The world's most-visited museum."},
    "3": {"index": 3, "title": "Empty page", "extract": ""},
}}}
COUNTRY = [{"currencies": {"EUR": {"name": "Euro"}}}]


def fake_get_json(url, params=None, timeout=10):
    if "geocoding" in url:
        return GEO
    if "forecast" in url:
        return FORECAST
    if "wikipedia" in url:
        return WIKI
    if "restcountries" in url:
        return COUNTRY
    raise AssertionError(url)


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(da, "CACHE_DIR", tmp_path)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


def test_weather_parsing(monkeypatch):
    monkeypatch.setattr(http, "get_json", fake_get_json)
    wi = weather.get_weather(48.85, 2.35)
    assert wi.avg_temp_c == 10.0 and wi.condition == "Overcast"


def test_attractions_filter_and_classify(monkeypatch):
    monkeypatch.setattr(http, "get_json", fake_get_json)
    res = places.get_attractions(48.85, 2.35)
    assert [a["name"] for a in res] == ["Eiffel Tower", "Louvre Museum"]
    assert res[1]["category"] == "museum"


def test_full_flow_without_llm(monkeypatch):
    monkeypatch.setattr(http, "get_json", fake_get_json)
    d = da.research_destination("Paris", use_llm=False)
    assert d.city == "Paris" and d.currency == "EUR" and len(d.attractions) == 2
    assert (da.CACHE_DIR / "paris.json").exists()  # اتحفظ في الكاش


def test_fallback_to_mock_when_api_down(monkeypatch):
    def boom(*a, **k):
        raise ConnectionError("down")
    monkeypatch.setattr(http, "get_json", boom)
    d = da.research_destination("Istanbul", use_llm=False)
    assert d.city == "Istanbul"


def test_unknown_city_and_api_down_raises(monkeypatch):
    def boom(*a, **k):
        raise ConnectionError("down")
    monkeypatch.setattr(http, "get_json", boom)
    with pytest.raises(da.DestinationResearchError):
        da.research_destination("Atlantis", use_llm=False)
