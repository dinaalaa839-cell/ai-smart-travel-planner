"""الأماكن السياحية القريبة عن طريق Wikipedia GeoSearch (مجاني وبدون API key)."""
from tools import http

WIKI_URL = "https://en.wikipedia.org/w/api.php"

# (keywords, category, cost_usd, duration_hours)
RULES = [
    (("museum", "gallery", "louvre"), "museum", 15, 2.5),
    (("cathedral", "church", "mosque", "temple", "basilica", "abbey"), "religious", 0, 1.0),
    (("park", "garden", "island", "lake", "beach", "river"), "nature", 0, 1.5),
    (("market", "bazaar", "mall", "shopping"), "shopping", 0, 2.0),
    (("tower", "palace", "castle", "bridge", "arch", "square", "fort"), "landmark", 12, 1.5),
]


def classify(name: str, description: str = "") -> tuple[str, float, float]:
    text = f"{name} {description[:120]}".lower()
    for keys, cat, cost, hours in RULES:
        if any(k in text for k in keys):
            return cat, cost, hours
    return "landmark", 8, 1.5


def get_attractions(lat: float, lon: float, limit: int = 12, radius_m: int = 10000) -> list[dict]:
    data = http.get_json(WIKI_URL, {
        "action": "query", "format": "json", "generator": "geosearch",
        "ggscoord": f"{lat}|{lon}", "ggsradius": radius_m, "ggslimit": limit,
        "prop": "extracts", "exintro": 1, "explaintext": 1, "exsentences": 2, "exlimit": "max",
    })
    pages = sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 999))
    out = []
    for p in pages:
        desc = (p.get("extract") or "").strip()
        if not desc:
            continue
        cat, cost, hours = classify(p["title"], desc)
        out.append({
            "name": p["title"], "category": cat, "description": desc,
            "estimated_cost_usd": cost, "duration_hours": hours,
            "location": f"{lat:.3f},{lon:.3f}",
        })
    return out
