"""تشغيل كامل لجزء Person 3 على بيانات اللي قبله.

بيستخدم:
- Destination Agent (Person 1) لو موجود، عشان ياخد DestinationData.
- handoff بتاع Budget Agent (Person 2) من data/person3_handoff_example.json.

التشغيل:
    python demo_person3.py
    python demo_person3.py Istanbul 1200 4
"""
import json
import sys
from pathlib import Path

from agents.hotel_transport_agent import find_stay_and_transport

ROOT = Path(__file__).resolve().parent
HANDOFF_FILE = ROOT / "data" / "person3_handoff_example.json"


def load_destination(city: str):
    """مخرجات Person 1، ولو الـ API وقع بنكمل من غيرها."""
    try:
        from agents.destination_agent import research_destination
        data = research_destination(city, use_llm=False)
        print(f"[Person 1] {data.city}, {data.country} | attractions: {len(data.attractions)}")
        return data
    except Exception as exc:
        print(f"[Person 1] skipped: {exc}")
        return None


def load_handoff(city: str, total_budget: float | None, days: int | None) -> dict:
    """handoff بتاع Person 2. لو المستخدم عدّل الميزانية، بنعيد حساب الحدود بنفس نسبه."""
    handoff = json.loads(HANDOFF_FILE.read_text(encoding="utf-8"))
    if total_budget is not None:
        handoff["total_budget_usd"] = float(total_budget)
    if days is not None:
        handoff["days"] = int(days)

    if total_budget is not None or days is not None:
        shares = handoff["allocation_percentages"]
        nights = max(handoff["days"] - 1, 1)
        hotel_total = round(handoff["total_budget_usd"] * shares["Hotel / Accommodation"] / 100, 2)
        transport_total = round(handoff["total_budget_usd"] * shares["Transportation"] / 100, 2)
        handoff.update(
            max_hotel_budget_total=hotel_total,
            max_hotel_budget_per_night=round(hotel_total / nights, 2),
            max_transport_budget_total=transport_total,
            max_transport_budget_per_day=round(transport_total / handoff["days"], 2),
        )
    handoff["destination"] = city.strip().lower()
    print(f"[Person 2] budget ${handoff['total_budget_usd']:.0f} / {handoff['days']} days "
          f"-> hotel cap ${handoff['max_hotel_budget_total']:.0f}, "
          f"transport cap ${handoff['max_transport_budget_total']:.0f}")
    return handoff


def main() -> None:
    city = sys.argv[1] if len(sys.argv) > 1 else "Paris"
    total_budget = float(sys.argv[2]) if len(sys.argv) > 2 else None
    days = int(sys.argv[3]) if len(sys.argv) > 3 else None

    destination = load_destination(city)
    handoff = load_handoff(city, total_budget, days)

    stay = find_stay_and_transport(city, budget_handoff=handoff, destination=destination)

    print(f"\n=== {stay.city} | {stay.nights} nights ===")
    print("Hotels inside the cap:")
    for hotel in stay.hotels:
        print(f"  - {hotel.name} ({hotel.area}) {hotel.category} | "
              f"${hotel.price_per_night_usd:.0f}/night | {hotel.rating}/10 | "
              f"${hotel.total_usd:.0f} total")
    print(f"Recommended: {stay.recommended_hotel} -> ${stay.hotels_total_usd:.0f}")
    print("\nTransport:")
    for option in stay.transport:
        print(f"  - {option.mode}: {option.from_place} -> {option.to_place} | "
              f"${option.price_usd:.0f} | {option.duration_hours}h")
    print(f"Transport total: ${stay.transport_total_usd:.0f}")
    print(f"\nGrand total: ${stay.grand_total_usd:.0f} | "
          f"within budget: {stay.within_budget} | status: {stay.budget_status}")
    if stay.needs_reallocation:
        print("Needs reallocation: yes, see the insights below.")
    print("\nInsights:")
    for line in stay.key_insights:
        print(f"  - {line}")


if __name__ == "__main__":
    main()
