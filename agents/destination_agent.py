"""Destination Research Agent (Person 1).

الاستخدام:
    from agents.destination_agent import research_destination
    data = research_destination("Paris", preferences="museums, food")

أو من الـ terminal:
    python -m agents.destination_agent Paris --prefs "museums, food"
"""
import argparse
import json
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

from schemas import Attraction, DestinationData
from tools import weather as w, places as p, country as c

load_dotenv()
log = logging.getLogger("destination_agent")

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "data" / "cache"
MOCK_FILE = ROOT / "data" / "mock_destinations.json"


class DestinationResearchError(Exception):
    pass


# ---------- Cache / Mock ----------
def _key(city: str) -> str:
    return city.strip().lower().replace(" ", "_")


def save_cache(data: DestinationData) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    (CACHE_DIR / f"{_key(data.city)}.json").write_text(data.model_dump_json(indent=2), encoding="utf-8")


def load_curated(city: str) -> DestinationData | None:
    """بيانات مظبوطة يدويا للمدن الشهيرة (من data/mock_destinations.json)."""
    if MOCK_FILE.exists():
        mocks = json.loads(MOCK_FILE.read_text(encoding="utf-8"))
        if _key(city) in mocks:
            return DestinationData.model_validate(mocks[_key(city)])
    return None


def _refresh_live_facts(data: DestinationData) -> None:
    """الطقس والعملة دايما من الـ API الحي، حتى لو الأماكن جاهزة."""
    geo = w.geocode(data.city)
    data.weather = w.get_weather(geo["lat"], geo["lon"])
    data.currency = c.get_currency(geo["country_code"])


def load_fallback(city: str) -> DestinationData | None:
    f = CACHE_DIR / f"{_key(city)}.json"
    if f.exists():
        return DestinationData.model_validate_json(f.read_text(encoding="utf-8"))
    if MOCK_FILE.exists():
        mocks = json.loads(MOCK_FILE.read_text(encoding="utf-8"))
        if _key(city) in mocks:
            return DestinationData.model_validate(mocks[_key(city)])
    return None


# ---------- Data gathering ----------
def gather_raw(city: str) -> dict:
    geo = w.geocode(city)
    weather = w.get_weather(geo["lat"], geo["lon"])
    attractions = p.get_attractions(geo["lat"], geo["lon"], geo["name"])
    try:
        currency = c.get_currency(geo["country_code"])
    except Exception as e:  # العملة مش مهمة لدرجة نوقّف عليها الـ Agent
        log.warning("currency lookup failed: %s", e)
        currency = "USD"
    return {"geo": geo, "weather": weather, "attractions": attractions, "currency": currency}


# ---------- Structuring ----------
def _build_without_llm(raw: dict) -> DestinationData:
    geo = raw["geo"]
    attractions = [Attraction(**a) for a in raw["attractions"][:8]]
    cats = sorted({a.category for a in attractions})
    return DestinationData(
        city=geo["name"], country=geo["country"], currency=raw["currency"],
        attractions=attractions,
        activities=[f"Explore {c} spots" for c in cats] or ["City walking tour"],
        weather=raw["weather"],
        key_insights=[
            f"Average temperature is about {raw['weather'].avg_temp_c}°C ({raw['weather'].condition}).",
            f"Local currency: {raw['currency']}.",
            f"{len(attractions)} main attractions found nearby.",
        ],
    )


def _build_with_llm(raw: dict, preferences: str) -> DestinationData:
    from langchain_anthropic import ChatAnthropic

    llm = ChatAnthropic(model=os.getenv("MODEL_NAME", "claude-sonnet-5-5"), temperature=0.2)
    structured = llm.with_structured_output(DestinationData)
    payload = {
        "city": raw["geo"]["name"], "country": raw["geo"]["country"], "currency": raw["currency"],
        "weather": raw["weather"].model_dump(), "candidate_attractions": raw["attractions"],
    }
    prompt = (
        "You are a destination research expert for a travel planner.\n"
        f"User preferences: {preferences or 'none'}\n\n"
        "From the raw data below, produce the DestinationData:\n"
        "- The candidate list may be low quality (nearest Wikipedia articles). Choose the 6-8 most famous, genuinely visit-worthy\n"
        "  attractions of the city using your own knowledge too; ignore candidates that are not tourist sights.\n"
        "- Match the user's preferences; write each description in 1-2 sentences.\n"
        "- Set realistic estimated_cost_usd per person (0 if free) and duration_hours.\n"
        "- Add 5+ activities (food, culture, experiences) and 3-5 practical key_insights.\n"
        "- Do NOT change city, country, currency or weather.\n\n"
        f"RAW DATA:\n{json.dumps(payload, ensure_ascii=False)}"
    )
    result: DestinationData = structured.invoke(prompt)
    # الحقايق (الطقس/العملة) من الـ API مش من الـ LLM
    result.weather = raw["weather"]
    result.currency = raw["currency"]
    return result


# ---------- Public API ----------
def research_destination(city: str, preferences: str = "", use_llm: bool = True) -> DestinationData:
    """الـ entry point اللي Person 4 هيستدعيه جوه LangGraph."""
    curated = load_curated(city)
    if curated:  # المدن اللي عندنا بيانات مظبوطة ليها: الأماكن جاهزة والطقس حي
        try:
            _refresh_live_facts(curated)
        except Exception as e:
            log.warning("Live weather refresh failed for %s: %s", city, e)
        return curated
    try:
        raw = gather_raw(city)
        if not raw["attractions"]:
            raise DestinationResearchError("No attractions found")
        if len(raw["attractions"]) < 4:
            # نتيجة ضعيفة: لو عندنا بيانات مظبوطة للمدينة دي (mock/cache) نستخدمها
            fb = load_fallback(city)
            if fb:
                log.warning("Only %d attractions found for %s, using curated fallback", len(raw["attractions"]), city)
                return fb
        if use_llm and os.getenv("ANTHROPIC_API_KEY"):
            try:
                data = _build_with_llm(raw, preferences)
            except Exception as e:
                log.warning("LLM step failed (%s), using rule-based output", e)
                data = _build_without_llm(raw)
        else:
            data = _build_without_llm(raw)
        save_cache(data)
        return data
    except Exception as e:
        log.warning("Live research failed for %s: %s", city, e)
        fallback = load_fallback(city)
        if fallback:
            return fallback
        raise DestinationResearchError(f"Could not research '{city}': {e}") from e


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser()
    ap.add_argument("city")
    ap.add_argument("--prefs", default="")
    ap.add_argument("--no-llm", action="store_true")
    a = ap.parse_args()
    print(research_destination(a.city, a.prefs, use_llm=not a.no_llm).model_dump_json(indent=2))
