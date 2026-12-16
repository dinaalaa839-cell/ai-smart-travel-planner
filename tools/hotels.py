"""الفنادق.

- المدن اللي عندنا ليها بيانات منسقة يدويًا: من data/mock_hotels.json.
- أي مدينة تانية: تقدير تقريبي حسب فئة المدينة، عشان الـ Agent يشتغل من غير ما يقع.

مفيش API حقيقي للأسعار هنا، والأسعار تقديرية للعرض التعليمي.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOCK_FILE = ROOT / "data" / "mock_hotels.json"

# فئة المدينة -> متوسط سعر الليلة للفرد
CITY_TIER = {"paris": 1, "dubai": 1, "istanbul": 2, "cairo": 2}
DEFAULT_TIER = 2

BASE_PRICE = {
    1: {"budget": 60, "mid": 130, "luxury": 300},
    2: {"budget": 35, "mid": 80, "luxury": 180},
}
BASE_RATING = {"budget": 7.6, "mid": 8.4, "luxury": 9.1}


def _key(city: str) -> str:
    return city.strip().lower().replace(" ", "_")


def load_curated(city: str) -> list[dict] | None:
    if MOCK_FILE.exists():
        mocks = json.loads(MOCK_FILE.read_text(encoding="utf-8"))
        if _key(city) in mocks:
            return mocks[_key(city)]
    return None


def estimate(city: str) -> list[dict]:
    """تقدير احتياطي لما المدينة مش في البيانات المنسقة."""
    tier = CITY_TIER.get(_key(city), DEFAULT_TIER)
    prices = BASE_PRICE[tier]
    return [
        {
            "name": f"{category.title()} hotel in {city}",
            "area": "city center",
            "category": category,
            "price_per_night_usd": prices[category],
            "rating": BASE_RATING[category],
            "notes": "Estimated price, not a live quote.",
        }
        for category in ("budget", "mid", "luxury")
    ]


def get_hotels(city: str, nights: int) -> list[dict]:
    """بترجع الفنادق بسعر الليلة والإجمالي لعدد الليالي."""
    hotels = load_curated(city) or estimate(city)
    return [
        {**h, "nights": nights, "total_usd": round(h["price_per_night_usd"] * nights, 2)}
        for h in hotels
    ]
