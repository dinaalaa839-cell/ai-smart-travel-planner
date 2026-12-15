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
    d = da.research_destination("Lyon", use_llm=False)  # مدينة من غير mock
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


def test_junk_filtered_and_deduped():
    cands = [
        {"name": "Notre-Dame de Paris", "description": "A medieval cathedral on the Île de la Cité."},
        {"name": "Archdiocese of Paris", "description": "An archdiocese of the Catholic Church."},
        {"name": "Notre-Dame fire", "description": "On 15 April 2019, a fire broke out."},
        {"name": "2017 Notre-Dame de Paris attack", "description": "On 6 June 2017, a man attacked police."},
        {"name": "Notre-Dame de Paris bombing attempt", "description": "On 4 September 2016, a car was found."},
        {"name": "Spire of Notre-Dame de Paris", "description": "The spire above the transept."},
        {"name": "Sainte-Chapelle", "description": "A royal chapel in the Gothic style."},
        {"name": "Old Church", "description": "It was a church located in the old town."},
    ]
    names = [c["name"] for c in places._select(cands, "Paris", 10)]
    assert names == ["Notre-Dame de Paris", "Sainte-Chapelle"]


def test_classify_whole_words():
    assert places.classify("Parked car incident")[0] == "landmark"  # 'park' داخل 'parked' مش nature
    assert places.classify("Luxembourg Gardens")[0] == "nature"


def test_currency_fallback_when_api_fails(monkeypatch):
    from tools import country

    def boom(*a, **k):
        raise ConnectionError("down")
    monkeypatch.setattr(http, "get_json", boom)
    assert country.get_currency("FR") == "EUR"
    assert country.get_currency("EG") == "EGP"


def test_opentripmap_path(monkeypatch):
    monkeypatch.setenv("OPENTRIPMAP_API_KEY", "k")

    def fake(url, params=None, timeout=10):
        if url.endswith("/radius"):
            return [
                {"name": "Louvre Museum", "xid": "1", "rate": 3, "dist": 500, "kinds": "museums,cultural", "point": {"lat": 48.86, "lon": 2.33}},
                {"name": "Eiffel Tower", "xid": "2", "rate": 3, "dist": 900, "kinds": "towers,architecture", "point": {"lat": 48.858, "lon": 2.294}},
                {"name": "", "xid": "3", "rate": 3, "dist": 10, "kinds": "x"},
            ]
        return {"wikipedia_extracts": {"text": "A famous place."}}
    monkeypatch.setattr(http, "get_json", fake)
    res = places.get_attractions(48.85, 2.35, "Paris")
    assert {r["name"] for r in res} == {"Louvre Museum", "Eiffel Tower"}
    assert next(r for r in res if r["name"] == "Louvre Museum")["category"] == "museum"


def test_weak_results_use_curated_fallback(monkeypatch):
    monkeypatch.setattr(http, "get_json", fake_get_json)  # نتيجتين بس
    d = da.research_destination("Paris", use_llm=False)
    assert len(d.attractions) >= 4  # جت من الـ mock المظبوط


def test_curated_city_uses_live_weather(monkeypatch):
    monkeypatch.setattr(http, "get_json", fake_get_json)
    d = da.research_destination("Paris", use_llm=False)
    assert d.weather.avg_temp_c == 10.0          # طقس حي من الـ fake API
    assert any("Eiffel" in a.name for a in d.attractions)  # أماكن مظبوطة


@pytest.mark.parametrize("city", ["Rome", "Tokyo", "London", "Barcelona", "New York"])
def test_more_curated_cities(monkeypatch, city):
    def boom(*a, **k):
        raise ConnectionError("down")
    monkeypatch.setattr(http, "get_json", boom)
    d = da.research_destination(city, use_llm=False)
    assert len(d.attractions) >= 5
