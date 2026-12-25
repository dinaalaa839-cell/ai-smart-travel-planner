"""Hotel & Transport Agent (Person 3).

الاستخدام من باقي الفريق:
    from agents.hotel_transport_agent import find_stay_and_transport
    stay = find_stay_and_transport(
        "Paris",
        budget_handoff=budget_output["handoff"],   # من Person 2
        destination=destination_data,             # من Person 1
    )

أو من الـ terminal:
    python -m agents.hotel_transport_agent Paris --handoff data/person3_handoff_example.json

مبدأ مهم: الأسعار بتيجي من البيانات (mock أو تقدير)، مش من الـ LLM.
الموديل مسموح له يكتب نصايح بس، عشان ما يخترعش أرقام.

كمان: لو مفيش خيار جوه حدود الميزانية، الـ Agent ما بينقلش فلوس من بند لبند لوحده.
بيرجع needs_reallocation=True مع اقتراح، والقرار للمستخدم أو للأوركستريتور.
"""
import argparse
import json
import logging
from pathlib import Path

from dotenv import load_dotenv

from schemas import Hotel, HotelTransportData, TransportOption
from tools.hotels import get_hotels
from tools.transport import get_transport

load_dotenv()
log = logging.getLogger("hotel_transport_agent")

# لو مفيش Budget Agent، بنخصص نسبة من الميزانية الكلية للفندق
DEFAULT_HOTEL_SHARE = 0.35


class HotelTransportError(Exception):
    pass


def _caps_from_handoff(handoff: dict) -> dict:
    """حدود الميزانية من Person 2."""
    return {
        "hotel_total": float(handoff["max_hotel_budget_total"]),
        "hotel_per_night": float(handoff["max_hotel_budget_per_night"]),
        "transport_total": float(handoff["max_transport_budget_total"]),
        "transport_per_day": float(handoff["max_transport_budget_per_day"]),
        "status": handoff.get("budget_status"),
        "days": int(handoff["days"]),
    }


def _caps_from_budget(budget_usd: float, hotel_share: float, days: int) -> dict:
    """بديل مبسط لما الـ Budget Agent لسه مش جاهز."""
    return {
        "hotel_total": round(budget_usd * hotel_share, 2),
        "hotel_per_night": round(budget_usd * hotel_share / max(days - 1, 1), 2),
        "transport_total": round(budget_usd * 0.15, 2),
        "transport_per_day": round(budget_usd * 0.15 / days, 2),
        "status": None,
        "days": days,
    }


def _filter_hotels(hotels: list[dict], caps: dict | None) -> tuple[list[dict], list[str], bool]:
    if not caps:
        return hotels, [], False

    fits = [
        h for h in hotels
        if h["total_usd"] <= caps["hotel_total"] and h["price_per_night_usd"] <= caps["hotel_per_night"]
    ]
    if fits:
        notes = [
            f"Hotel cap is ${caps['hotel_total']:.0f} total "
            f"(${caps['hotel_per_night']:.0f}/night); {len(fits)} of {len(hotels)} options fit."
        ]
        return fits, notes, False

    cheapest = min(hotels, key=lambda h: h["total_usd"])
    over = cheapest["total_usd"] - caps["hotel_total"]
    notes = [
        f"No hotel fits the ${caps['hotel_total']:.0f} cap. The cheapest is {cheapest['name']} "
        f"at ${cheapest['total_usd']:.0f}, which is ${over:.0f} over.",
        f"Proposed reallocation: move about ${over:.0f} from the attractions or contingency "
        f"allocation to accommodation, or shorten the stay. This needs the user's approval.",
    ]
    return [cheapest], notes, True


def _filter_transport(options: list[dict], caps: dict | None, days: int) -> tuple[list[dict], list[str], bool]:
    """بيرشح الانتقالات على الحد الكلي والحد اليومي (max_transport_budget_per_day)."""
    if not caps:
        return options, [], False

    daily_cap = caps["transport_per_day"]
    fits, over_daily = [], []
    for option in options:
        if option["price_usd"] > caps["transport_total"]:
            continue
        per_day = round(option["price_usd"] / days, 2)
        if per_day > daily_cap:
            over_daily.append((option, per_day))
            continue
        fits.append(option)

    if fits:
        total = sum(o["price_usd"] for o in fits)
        notes = [
            f"Transport caps are ${caps['transport_total']:.0f} total and "
            f"${daily_cap:.2f}/day; the selected options add up to ${total:.0f} "
            f"(${total / days:.2f}/day)."
        ]
        if over_daily:
            dropped = ", ".join(f"{o['mode']} (${pd:.2f}/day)" for o, pd in over_daily)
            notes.append(f"Left out for exceeding the daily cap: {dropped}.")
        return fits, notes, False

    cheapest = min(options, key=lambda o: o["price_usd"])
    notes = [
        f"No transport option fits both the ${caps['transport_total']:.0f} total and "
        f"${daily_cap:.2f}/day caps; the cheapest is {cheapest['mode']} at "
        f"${cheapest['price_usd']:.0f}."
    ]
    return [cheapest], notes, True


def find_stay_and_transport(
    city: str,
    nights: int | None = None,
    budget_handoff: dict | None = None,
    destination=None,
    budget_usd: float | None = None,
    hotel_share: float = DEFAULT_HOTEL_SHARE,
) -> HotelTransportData:
    """الـ entry point اللي Person 4 هيستدعيه جوه LangGraph."""
    if budget_handoff is not None and budget_usd is not None:
        raise HotelTransportError("Pass either budget_handoff or budget_usd, not both.")

    caps = None
    if budget_handoff is not None:
        caps = _caps_from_handoff(budget_handoff)
        if nights is None:
            nights = max(caps["days"] - 1, 1)
    elif budget_usd is not None:
        if budget_usd <= 0:
            raise HotelTransportError("budget_usd must be positive when given")
        caps = _caps_from_budget(budget_usd, hotel_share, nights or 3)

    if nights is not None and nights <= 0:
        raise HotelTransportError("nights must be at least 1")
    nights = nights or 3

    hotels_raw = get_hotels(city, nights)
    if not hotels_raw:
        raise HotelTransportError(f"No hotels found for '{city}'")

    hotels_raw, hotel_notes, hotel_realloc = _filter_hotels(hotels_raw, caps)
    transport_raw, transport_notes, transport_realloc = _filter_transport(get_transport(city, nights), caps, nights)

    hotels = [Hotel(**h) for h in hotels_raw]
    transport = [TransportOption(**t) for t in transport_raw]

    # المستخدم بيختار فندق واحد، فالتكلفة بتتحسب على المقترح مش على مجموع الخيارات
    recommended = max(hotels, key=lambda h: (h.rating, -h.total_usd))
    hotels_total = round(recommended.total_usd, 2)
    transport_total = round(sum(t.price_usd for t in transport), 2)
    grand_total = round(hotels_total + transport_total, 2)

    within_budget = None
    if caps:
        within_budget = hotels_total <= caps["hotel_total"] and transport_total <= caps["transport_total"]

    cheapest = min(hotels, key=lambda h: h.total_usd)

    insights = hotel_notes + transport_notes
    insights.append(
        f"Cheapest stay: {cheapest.name} at ${cheapest.price_per_night_usd:.0f}/night "
        f"(${cheapest.total_usd:.0f} for {nights} nights)."
    )
    insights.append(
        f"Recommended: {recommended.name} ({recommended.rating}/10) in {recommended.area}, "
        f"${recommended.total_usd:.0f} for {nights} nights."
    )
    if destination is not None:
        insights.append(
            f"Stay is planned around {destination.city}; entry fees for its "
            f"{len(destination.attractions)} attractions are counted by the Budget Agent, not here."
        )
    if within_budget is True:
        insights.append(f"Hotels (${hotels_total:.0f}) and transport (${transport_total:.0f}) are both inside their caps.")
    elif within_budget is False:
        insights.append("At least one category is over its cap; see the reallocation note above.")
    else:
        insights.append("No budget caps were provided, so the budget check is skipped.")

    return HotelTransportData(
        city=city.strip().title(),
        nights=nights,
        hotels=hotels,
        recommended_hotel=recommended.name,
        transport=transport,
        hotels_total_usd=hotels_total,
        transport_total_usd=transport_total,
        grand_total_usd=grand_total,
        hotel_budget_usd=caps["hotel_total"] if caps else None,
        transport_budget_usd=caps["transport_total"] if caps else None,
        budget_status=caps["status"] if caps else None,
        within_budget=within_budget,
        needs_reallocation=hotel_realloc or transport_realloc,
        key_insights=insights,
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser()
    ap.add_argument("city")
    ap.add_argument("--nights", type=int, default=None)
    ap.add_argument("--days", type=int, default=None, help="عدد أيام الرحلة (للتوافق مع Person 2)")
    ap.add_argument("--budget", type=float, default=None, help="ميزانية كلية بديلة")
    ap.add_argument("--handoff", default=None, help="مسار ملف person3_handoff.json")
    a = ap.parse_args()

    handoff = None
    if a.handoff:
        handoff = json.loads(Path(a.handoff).read_text(encoding="utf-8"))

    nights = a.nights if a.nights is not None else (max(a.days - 1, 1) if a.days else None)
    print(find_stay_and_transport(
        a.city, nights=nights, budget_handoff=handoff, budget_usd=a.budget
    ).model_dump_json(indent=2))
