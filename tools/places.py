"""الأماكن السياحية.

- لو فيه OPENTRIPMAP_API_KEY: بنستخدم OpenTripMap (بيرتّب حسب الشهرة، أفضل جودة).
- من غيره: Wikipedia GeoSearch مع فلترة للمقالات اللي مش أماكن زيارة (أحداث، هيئات، أماكن اندثرت).
"""
import os
import re

from tools import http

WIKI_URL = "https://en.wikipedia.org/w/api.php"
OTM_URL = "https://api.opentripmap.com/0.1/en/places"

# category -> (cost_usd, duration_hours) تقديرات مبدئية، والـ LLM بيحسّنها
DEFAULTS = {
    "museum": (15, 2.5), "religious": (0, 1.0), "nature": (0, 1.5),
    "shopping": (0, 2.0), "food": (10, 1.0), "landmark": (10, 1.5),
}

RULES = [  # (كلمات كاملة, category)
    (("museum", "gallery"), "museum"),
    (("cathedral", "church", "mosque", "temple", "basilica", "abbey", "synagogue"), "religious"),
    (("park", "garden", "island", "lake", "beach", "river", "waterfall"), "nature"),
    (("market", "bazaar", "souk", "mall", "shopping"), "shopping"),
    (("tower", "palace", "castle", "bridge", "arch", "square", "fort", "citadel", "monument"), "landmark"),
]

BAD_TITLE = re.compile(
    r"\b(attack|bombing|attempt|fire|murder|massacre|shooting|riot|siege|protest|diocese|archdiocese|"
    r"history|list|election|battle|treaty|incident|disaster|crash|trial|affair|district|arrondissement|"
    r"department|municipality|university|school|station|hospital|company|club)\b", re.I)
EVENT_DESC = re.compile(r"^\s*On \d{1,2} \w+ \d{4}|^\s*In \d{4},", re.I)
DEFUNCT_DESC = re.compile(r"\b(was|were) (a|an|the)\b", re.I)
STOP = {"de", "of", "the", "des", "du", "la", "le", "and", "paris"}


def _has(text: str, words) -> bool:
    return re.search(r"\b(?:%s)s?\b" % "|".join(words), text, re.I) is not None


def classify(name: str, description: str = "") -> tuple[str, float, float]:
    text = f"{name} {description[:120]}"
    for words, cat in RULES:
        if _has(text, words):
            return (cat, *DEFAULTS[cat])
    return ("landmark", *DEFAULTS["landmark"])


def _is_junk(name: str, desc: str) -> bool:
    first_sentence = desc.split(". ")[0]
    return bool(BAD_TITLE.search(name) or EVENT_DESC.search(desc) or DEFUNCT_DESC.search(first_sentence))


def _words(name: str, city: str) -> set[str]:
    skip = STOP | set(re.findall(r"\w+", city.lower()))
    return {w for w in re.findall(r"\w+", name.lower()) if len(w) >= 4 and w not in skip}


def _select(cands: list[dict], city: str, limit: int) -> list[dict]:
    """فلترة المقالات الغلط + منع تكرار نفس المكان (مثلا 5 مقالات عن نوتردام)."""
    chosen, seen = [], {}
    for c in cands:
        if _is_junk(c["name"], c["description"]):
            continue
        ws = _words(c["name"], city)
        if any(seen.get(w, 0) >= 1 for w in ws):
            continue
        for w in ws:
            seen[w] = seen.get(w, 0) + 1
        chosen.append(c)
        if len(chosen) >= limit:
            break
    return chosen


def _wiki(lat: float, lon: float, city: str, limit: int, radius_m: int) -> list[dict]:
    data = http.get_json(WIKI_URL, {
        "action": "query", "format": "json", "generator": "geosearch",
        "ggscoord": f"{lat}|{lon}", "ggsradius": radius_m, "ggslimit": 20,
        "prop": "extracts", "exintro": 1, "explaintext": 1, "exsentences": 2, "exlimit": "max",
    })
    pages = sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 999))
    cands = []
    for p in pages:
        desc = (p.get("extract") or "").strip()
        if desc:
            cands.append({"name": p["title"], "description": desc})
    out = []
    for c in _select(cands, city, limit):
        cat, cost, hours = classify(c["name"], c["description"])
        out.append({**c, "category": cat, "estimated_cost_usd": cost, "duration_hours": hours,
                    "location": f"{lat:.3f},{lon:.3f}"})
    return out


def _cat_from_kinds(kinds: str) -> str:
    if "museums" in kinds:
        return "museum"
    if any(k in kinds for k in ("religion", "churches", "cathedrals", "mosques")):
        return "religious"
    if any(k in kinds for k in ("natural", "gardens_and_parks", "beaches")):
        return "nature"
    if any(k in kinds for k in ("shops", "marketplaces")):
        return "shopping"
    return "landmark"


def _opentripmap(lat: float, lon: float, city: str, limit: int, radius_m: int, key: str) -> list[dict]:
    items = http.get_json(f"{OTM_URL}/radius", {
        "radius": radius_m, "lon": lon, "lat": lat, "rate": "3h",
        "kinds": "interesting_places", "limit": 50, "format": "json", "apikey": key})
    items = [i for i in items if i.get("name")]
    items.sort(key=lambda i: (-(i.get("rate") or 0), i.get("dist") or 0))
    out = []
    for i in items:
        if len(out) >= limit * 2:
            break
        try:
            detail = http.get_json(f"{OTM_URL}/xid/{i['xid']}", {"apikey": key})
        except Exception:
            detail = {}
        desc = ((detail.get("wikipedia_extracts") or {}).get("text") or "").strip()
        kinds = i.get("kinds", "")
        cat = _cat_from_kinds(kinds)
        cost, hours = DEFAULTS[cat]
        pt = i.get("point") or {}
        out.append({"name": i["name"], "description": desc or f"{i['name']} ({kinds.split(',')[0].replace('_', ' ')}) in {city}",
                    "category": cat, "estimated_cost_usd": cost, "duration_hours": hours,
                    "location": f"{pt.get('lat', lat):.3f},{pt.get('lon', lon):.3f}"})
    return _select(out, city, limit)


def get_attractions(lat: float, lon: float, city: str = "", limit: int = 12, radius_m: int = 10000) -> list[dict]:
    key = os.getenv("OPENTRIPMAP_API_KEY")
    if key:
        try:
            res = _opentripmap(lat, lon, city, limit, radius_m, key)
            if res:
                return res
        except Exception:
            pass  # نرجع لـ Wikipedia
    return _wiki(lat, lon, city, limit, radius_m)
