"""Deterministic budget allocation engine and LangGraph-compatible adapter."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from schemas import (
    BudgetAgentInput, BudgetAgentOutput, BudgetStatus, CategoryAllocation,
    DailyBudgetSummary, DestinationInfo, HandoffToTransportHotelAgent,
)

BASE_WEIGHTS = {
    "hotel": 0.35,
    "transport": 0.15,
    "food": 0.25,
    "attractions": 0.20,
    "buffer": 0.05,
}


def _preference_text(preferences: Any) -> str:
    if isinstance(preferences, dict):
        return " ".join(f"{k} {v}" for k, v in preferences.items()).lower()
    if isinstance(preferences, list):
        return " ".join(map(str, preferences)).lower()
    return str(preferences or "").lower()


def _weights_for(preferences: Any, days: int) -> dict[str, float]:
    """Apply explicit preference adjustments, then normalize to exactly 100%."""
    w = BASE_WEIGHTS.copy()
    p = _preference_text(preferences)

    if any(term in p for term in ("budget", "backpacker", "cheap", "economy")):
        w.update(hotel=w["hotel"] - .07, transport=w["transport"] + .01,
                 food=w["food"] - .02, attractions=w["attractions"] + .03,
                 buffer=w["buffer"] + .05)
    if any(term in p for term in ("luxury", "comfort", "premium")):
        w.update(hotel=w["hotel"] + .10, transport=w["transport"] + .02,
                 food=w["food"] + .03, attractions=w["attractions"] - .10,
                 buffer=w["buffer"] - .05)
    if any(term in p for term in ("foodie", "food", "culinary")):
        w["food"] += .08
        w["hotel"] -= .03
        w["transport"] -= .02
        w["attractions"] -= .03
    if any(term in p for term in ("sightseeing", "museum", "history", "attraction")):
        w["attractions"] += .08
        w["hotel"] -= .03
        w["transport"] -= .02
        w["food"] -= .03

    if days >= 7:
        w["hotel"] -= .02
        w["transport"] -= .02
        w["food"] += .02
        w["attractions"] += .01
        w["buffer"] += .01
    elif days <= 2:
        w["hotel"] += .03
        w["transport"] += .02
        w["food"] += .01
        w["attractions"] -= .04
        w["buffer"] -= .02

    # Keep every category non-negative before normalizing.
    w = {key: max(0.0, value) for key, value in w.items()}
    total = sum(w.values())
    return {key: value / total for key, value in w.items()}


def _money(value: float) -> float:
    return round(max(0.0, value) + 1e-9, 2)


class BudgetAgent:
    """Standalone budget agent. All financial arithmetic is performed in Python."""

    def __init__(self, destinations_path: str | Path | None = None):
        default_path = Path(__file__).with_name("mock_destinations.json")
        self.destinations_path = Path(destinations_path or default_path)
        self.destinations = self._load_destinations()

    def _load_destinations(self) -> dict[str, dict[str, Any]]:
        if not self.destinations_path.exists():
            return {}
        with self.destinations_path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, dict):
            raise ValueError("mock_destinations.json must contain a JSON object.")
        return data

    def _resolve_destination(self, request: BudgetAgentInput) -> DestinationInfo | None:
        if request.destination_info is not None:
            return DestinationInfo.model_validate(request.destination_info)
        raw = self.destinations.get(request.destination)
        return DestinationInfo.model_validate(raw) if raw else None

    def run(self, input_data: BudgetAgentInput | dict[str, Any]) -> BudgetAgentOutput:
        request = BudgetAgentInput.model_validate(input_data)
        destination_info = self._resolve_destination(request)
        weights = _weights_for(request.preferences, request.days)
        budget = request.total_budget_usd

        # Allocate the complete budget, with rounding residue assigned to buffer.
        amounts = {key: _money(budget * weight) for key, weight in weights.items()}
        amounts["buffer"] = _money(budget - sum(
            amounts[key] for key in ("hotel", "transport", "food", "attractions")
        ))

        attractions = destination_info.attractions if destination_info else []
        estimated_attractions = _money(sum(a.estimated_cost_usd for a in attractions))
        nights = max(request.days - 1, 1)
        # "Remaining" replaces the attraction allocation target with the actual
        # dataset estimate, avoiding counting the same attraction money twice.
        projected_spend = (
            amounts["hotel"] + amounts["transport"] + amounts["food"]
            + amounts["buffer"] + estimated_attractions
        )
        remaining = round(budget - projected_spend, 2)

        if budget <= 0 or remaining < 0:
            status = BudgetStatus.OVER_BUDGET
        elif remaining >= budget * 0.10:
            status = BudgetStatus.COMFORTABLE
        else:
            status = BudgetStatus.TIGHT

        labels = {
            "hotel": ("Hotel / Accommodation", "Maximum accommodation allowance."),
            "transport": ("Transportation", "Ground and local transportation allowance."),
            "food": ("Food & Dining", "Meals, snacks, and dining allowance."),
            "attractions": ("Attractions & Activities", "Planned allowance for paid attractions."),
            "buffer": ("Contingency", "Small reserve for unexpected costs."),
        }
        allocations = [
            CategoryAllocation(
                category=labels[key][0],
                amount_usd=amounts[key],
                percentage=round(weights[key] * 100, 2),
                per_day_usd=_money(amounts[key] / request.days),
                purpose=labels[key][1],
            )
            for key in ("hotel", "transport", "food", "attractions", "buffer")
        ]
        percentages = {labels[k][0]: round(weights[k] * 100, 2) for k in weights}

        # A transparent daily planning view; attractions use the greater of the
        # allocated daily target and the dataset estimate spread over trip days.
        daily_rows = []
        for day in range(1, request.days + 1):
            daily_rows.append(DailyBudgetSummary(
                day_number=day,
                total_budget_usd=_money(budget / request.days),
                hotel_usd=_money(amounts["hotel"] / request.days),
                transport_usd=_money(amounts["transport"] / request.days),
                food_usd=_money(amounts["food"] / request.days),
                attractions_activities_usd=_money(estimated_attractions / request.days),
                contingency_usd=_money(amounts["buffer"] / request.days),
            ))
        daily_summary = DailyBudgetSummary(
            day_number=1,
            total_budget_usd=_money(budget / request.days),
            hotel_usd=_money(amounts["hotel"] / request.days),
            transport_usd=_money(amounts["transport"] / request.days),
            food_usd=_money(amounts["food"] / request.days),
            attractions_activities_usd=_money(estimated_attractions / request.days),
            contingency_usd=_money(amounts["buffer"] / request.days),
        )

        tips = [
            "Set a daily spending ceiling and check actual spending against it each evening.",
            "Keep the contingency allocation separate; use it only for unexpected costs.",
        ]
        if destination_info:
            tips.extend(destination_info.key_insights)
            city = destination_info.city
            if any(t in _preference_text(request.preferences) for t in ("budget", "backpacker", "cheap")):
                tips.append(f"In {city}, prioritize free or low-cost sights before adding paid experiences.")
            if "food" in _preference_text(request.preferences) or "foodie" in _preference_text(request.preferences):
                tips.append(f"Reserve the food allowance for local specialties in {city}; balance premium meals with casual local options.")
        else:
            tips.extend([
                "Destination data was not found; attraction costs are treated as unknown (zero dataset estimate), not as confirmed free entry.",
                "Ask Person 1 to provide structured destination research before final hotel and transport selection.",
            ])

        notes = [
            f"Use max_hotel_budget_total=${amounts['hotel']:.2f} as the total accommodation cap.",
            f"Use max_hotel_budget_per_night=${_money(amounts['hotel']/nights):.2f}; this assumes max(days - 1, 1) nights.",
            f"Keep transport within ${amounts['transport']:.2f} total and ${_money(amounts['transport']/request.days):.2f} per day.",
            f"Food is planned at ${amounts['food']:.2f} total (${_money(amounts['food']/request.days):.2f}/day).",
            f"Dataset attractions estimate is ${estimated_attractions:.2f}; confirm selected attractions and live prices before booking.",
            f"Budget status is '{status.value}'. Do not exceed the caps without returning to the user for approval.",
        ]
        if remaining < 0:
            notes.append(f"Projected deficit is ${abs(remaining):.2f}; Person 3 should prioritize lower-cost options and flag the shortfall.")
        else:
            notes.append(f"Projected uncommitted amount after dataset attraction estimate is ${remaining:.2f}.")

        handoff = HandoffToTransportHotelAgent(
            destination=request.destination,
            days=request.days,
            total_budget_usd=budget,
            max_hotel_budget_total=amounts["hotel"],
            max_hotel_budget_per_night=_money(amounts["hotel"] / nights),
            max_transport_budget_total=amounts["transport"],
            max_transport_budget_per_day=_money(amounts["transport"] / request.days),
            food_budget_total=amounts["food"],
            food_budget_per_day=_money(amounts["food"] / request.days),
            attractions_activities_budget_total=amounts["attractions"],
            estimated_attractions_cost_usd=estimated_attractions,
            remaining_or_deficit_usd=remaining,
            budget_status=status,
            allocation_percentages=percentages,
            handoff_notes_for_person_3=notes,
        )
        return BudgetAgentOutput(
            destination=request.destination,
            country=destination_info.country if destination_info else None,
            currency=destination_info.currency if destination_info else None,
            days=request.days,
            total_budget_usd=budget,
            allocations=allocations,
            allocation_percentages=percentages,
            daily_budget=daily_summary,
            daily_breakdown=daily_rows,
            estimated_attractions_cost_usd=estimated_attractions,
            remaining_or_deficit_usd=remaining,
            budget_status=status,
            money_saving_tips=list(dict.fromkeys(tips)),
            handoff_notes_for_person_3=notes,
            handoff=handoff,
        )

    @staticmethod
    def save_outputs(
        result: BudgetAgentOutput,
        output_dir: str | Path = "outputs",
    ) -> dict[str, Path]:
        """Save the complete result and Person 3 handoff as separate JSON files.

        The method is deliberately separate from ``run`` so graph execution and
        unit tests remain free of filesystem side effects unless saving is asked for.
        """
        target_dir = Path(output_dir)
        target_dir.mkdir(parents=True, exist_ok=True)

        full_output_path = target_dir / "budget_output.json"
        handoff_path = target_dir / "person3_handoff.json"

        full_output_path.write_text(
            result.model_dump_json(indent=2), encoding="utf-8"
        )
        handoff_path.write_text(
            result.handoff.model_dump_json(indent=2), encoding="utf-8"
        )
        return {
            "budget_output": full_output_path,
            "person3_handoff": handoff_path,
        }

    def invoke(self, state: dict[str, Any]) -> dict[str, Any]:
        """LangGraph-style adapter; returns only the new budget output key."""
        request = state.get("budget_input", state)
        result = self.run(request)
        return {"budget_agent_output": result.model_dump(mode="json")}


def budget_agent_node(state: dict[str, Any]) -> dict[str, Any]:
    """LangGraph node. Preserve unrelated state by returning a partial update."""
    agent = BudgetAgent()
    request = state.get("budget_input")
    if request is None:
        request = {
            "destination": state.get("destination", ""),
            "total_budget_usd": state.get("total_budget_usd", 0),
            "days": state.get("days", 0),
            "preferences": state.get("preferences", []),
            "destination_info": state.get("destination_info"),
        }
    output = agent.run(request)
    return {"budget_agent_output": output.model_dump(mode="json")}
