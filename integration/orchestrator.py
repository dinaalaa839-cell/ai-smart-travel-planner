"""Main orchestrator for the AI Smart Travel Planner."""

from rag.retriever import retrieve
from integration.destination_adapter import run_destination_agent
from integration.budget_adapter import run_budget_agent
from integration.hotel_transport_adapter import run_hotel_transport_agent


def plan_trip(
    city: str,
    total_budget_usd: float,
    days: int,
    preferences: list[str] | None = None,
    use_llm: bool = False,
) -> dict:
    """
    Run all travel agents and combine their results.
    """

    preferences = preferences or []

    # Step 1: Get destination information
    destination = run_destination_agent(
        city=city,
        preferences=", ".join(preferences),
        use_llm=use_llm,
    )

    # Step 2: Calculate and distribute the budget
    budget = run_budget_agent(
        destination=city.lower(),
        total_budget_usd=total_budget_usd,
        days=days,
        preferences=preferences,
        destination_info=destination,
    )

    # Step 3: Find hotels and transportation
    stay = run_hotel_transport_agent(
        city=city,
        budget_handoff=budget["handoff"],
        destination=destination,
    )

    # RAG: add passages from our own documents
    hits = retrieve(city, " ".join(preferences))
    destination["key_insights"] += [
        f"{h['text']} (source: {h['source']})" for h in hits
    ]

    # Step 4: Combine all results
    return {
        "destination": destination,
        "budget": budget,
        "hotel_transport": stay,
    }
