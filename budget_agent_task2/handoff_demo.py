"""Run: python handoff_demo.py

Creates outputs/budget_output.json and outputs/person3_handoff.json.
"""
import json
from pathlib import Path

from budget_agent import BudgetAgent


def main() -> None:
    project_dir = Path(__file__).resolve().parent
    agent = BudgetAgent(project_dir / "mock_destinations.json")
    request = {
        "destination": "paris",
        "total_budget_usd": 1800,
        "days": 5,
        "preferences": ["budget", "sightseeing"],
    }

    result = agent.run(request)
    saved_files = agent.save_outputs(result, project_dir / "outputs")

    print("\n=== BUDGET SUMMARY ===")
    print(f"Destination: {result.destination.title()}, {result.country}")
    print(f"Budget: ${result.total_budget_usd:,.2f} | Days: {result.days}")
    print(f"Status: {result.budget_status.value}")
    for allocation in result.allocations:
        print(
            f"- {allocation.category}: ${allocation.amount_usd:.2f} "
            f"({allocation.percentage:.1f}%)"
        )
    print(
        "Estimated attractions (all dataset entries): "
        f"${result.estimated_attractions_cost_usd:.2f}"
    )
    print(f"Remaining / deficit: ${result.remaining_or_deficit_usd:.2f}")

    print("\n=== PERSON 3 HANDOFF JSON ===")
    print(json.dumps(result.handoff.model_dump(mode="json"), indent=2))

    print("\n=== JSON FILES SAVED ===")
    for label, path in saved_files.items():
        print(f"{label}: {path}")


if __name__ == "__main__":
    main()
