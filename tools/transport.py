"""وسايل الانتقال.

نفس فلسفة الفنادق: بيانات منسقة للمدن المشهورة، وتقدير احتياطي لأي مدينة تانية.
كل الأسعار للفرد وبالدولار وتقديرية.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOCK_FILE = ROOT / "data" / "mock_transport.json"


def _key(city: str) -> str:
    return city.strip().lower().replace(" ", "_")


def load_curated(city: str) -> list[dict] | None:
    if MOCK_FILE.exists():
        mocks = json.loads(MOCK_FILE.read_text(encoding="utf-8"))
        if _key(city) in mocks:
            return mocks[_key(city)]
    return None


def estimate(city: str) -> list[dict]:
    return [
        {
            "mode": "airport_transfer",
            "from_place": f"{city} airport",
            "to_place": "city center",
            "price_usd": 15.0,
            "duration_hours": 0.75,
            "notes": "Estimated taxi or shuttle ride.",
        },
        {
            "mode": "metro",
            "from_place": "city center",
            "to_place": "main attractions",
            "price_usd": 2.0,
            "duration_hours": 0.4,
            "notes": "Estimated single public transport ticket.",
        },
    ]


def get_transport(city: str, days: int) -> list[dict]:
    """بترجع خيارات الانتقال، وخيارات التنقل اليومي مضروبة في عدد الأيام."""
    options = load_curated(city) or estimate(city)
    out = []
    for option in options:
        item = dict(option)
        if item.pop("per_day", False):
            item["price_usd"] = round(item["price_usd"] * days, 2)
            item["notes"] = f"{item['notes']} (for {days} days)".strip()
        out.append(item)
    return out
