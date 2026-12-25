# Person 2 — Budget Agent (AI Smart Travel Planner)

## Included files
- `schemas.py`: Pydantic v2 input/output contracts and validation.
- `budget_agent.py`: deterministic allocation engine, class interface, and LangGraph node.
- `handoff_demo.py`: runnable Paris example, exact Person 3 payload, and automatic JSON file export.
- `outputs/budget_output.json`: generated full Budget Agent result.
- `outputs/person3_handoff.json`: generated Person 3 handoff contract only.
- `test_budget_agent.py`: pytest coverage for reconciliation, daily math, status, and edge cases.
- `mock_destinations.json`: the supplied destination dataset, unchanged.

## Setup
Python 3.10+ is required. Install:
```bash
pip install "pydantic>=2,<3" pytest
```
Run:
```bash
python handoff_demo.py
pytest -q
```

Every successful demo run automatically creates/overwrites these files inside the project:
- `outputs/budget_output.json` — complete validated Budget Agent output (allocations, daily breakdown, status, tips, and nested handoff).
- `outputs/person3_handoff.json` — only the typed handoff object intended for Person 3.

The same behavior is available programmatically through `agent.save_outputs(result, output_dir="outputs")`. The core `run()` method does not write files by itself, keeping normal agent execution side-effect-free.
No LangChain/LangGraph dependency is required for the standalone class. The node follows the LangGraph partial-state-update convention and can be registered directly as a graph node.

## Input contract
`BudgetAgentInput` accepts:
- `destination`: dataset key, e.g. `paris`, `new_york`.
- `total_budget_usd`: total trip budget in USD; negative values are rejected, zero is accepted and classified as `over_budget`.
- `days`: positive integer; zero/missing/negative values are rejected.
- `preferences`: list, string, or dictionary (e.g. `["budget", "foodie"]`).
- `destination_info`: optional structured destination object. If omitted, the agent loads the matching city from `mock_destinations.json`.

The supplied dataset keys are `paris`, `istanbul`, `dubai`, `cairo`, `rome`, `tokyo`, `london`, `barcelona`, and `new_york`. Unknown keys use a safe fallback: no destination-derived attraction estimate, and the output explicitly says the destination data is missing.

## Allocation logic
Base weights:
| Category | Base share |
|---|---:|
| Hotel / Accommodation | 35% |
| Transportation | 15% |
| Food & Dining | 25% |
| Attractions & Activities | 20% |
| Contingency | 5% |

Preference adjustments are deterministic keyword rules:
- `budget`, `backpacker`, `cheap`, `economy`: reduce hotel/food, increase attractions and contingency.
- `luxury`, `comfort`, `premium`: increase hotel/transport/food and reduce attractions/contingency.
- `foodie`, `food`, `culinary`: increase food.
- `sightseeing`, `museum`, `history`, `attraction`: increase attractions.
- Trips of 7+ days shift a small share toward food, attractions, and contingency; trips of 1–2 days shift toward hotel, transport, and food.
Weights are normalized after adjustments. Allocations are rounded to cents; rounding residue is assigned to contingency, so category amounts reconcile exactly to the input budget.

### Attraction estimate and status
`estimated_attractions_cost_usd` is the sum of `estimated_cost_usd` for **all attractions in the supplied destination record**. It is not a personalized itinerary or an estimate of only the attractions selected by the user. Person 1 / Person 4 can later pass a filtered `destination_info` if the team wants selected attractions only.

`remaining_or_deficit_usd` is calculated as:
`total budget - (hotel allocation + transport allocation + food allocation + contingency + dataset attraction estimate)`.
The attractions allocation is not added again because the actual dataset estimate replaces that planning allowance in this projection. A negative result means projected costs exceed the budget.

Status rules:
- `over_budget`: zero budget or projected remaining is negative.
- `comfortable`: remaining is at least 10% of total budget.
- `tight`: remaining is non-negative but below 10% of total budget.

## Person 3 handoff — fields to consume
Person 3 should read `BudgetAgentOutput.handoff` (or `budget_agent_output["handoff"]` after serialization):
- `max_hotel_budget_total`: total accommodation cap for the stay.
- `max_hotel_budget_per_night`: accommodation cap per night. Because input only contains trip `days`, nights are assumed to be `max(days - 1, 1)`.
- `max_transport_budget_total`: total transport cap.
- `max_transport_budget_per_day`: daily transport cap.
- `food_budget_total`, `food_budget_per_day`: food allocation for planning context; not hotel/transport spend.
- `attractions_activities_budget_total`: planned attractions allocation.
- `estimated_attractions_cost_usd`: sum of all dataset attraction estimates.
- `remaining_or_deficit_usd`, `budget_status`, `allocation_percentages`, `handoff_notes_for_person_3`.

Person 3 should filter hotels and transport options against the corresponding caps, compare candidate totals against the total and per-night/per-day caps, and flag if no suitable option fits. Do not silently move money between categories; return a proposed reallocation to the orchestrator/user if needed.

## Person 4 / LangGraph integration
The node reads either a nested `budget_input` or top-level fields (`destination`, `total_budget_usd`, `days`, `preferences`, optional `destination_info`) and returns only:
```python
{"budget_agent_output": <JSON-serializable output dict>}
```
It does not mutate or overwrite the incoming state. Example:
```python
from budget_agent import budget_agent_node

# In a StateGraph:
builder.add_node("budget_agent", budget_agent_node)
```
Or call directly:
```python
agent = BudgetAgent()
output = agent.run({
    "destination": "paris",
    "total_budget_usd": 1800,
    "days": 5,
    "preferences": ["budget", "sightseeing"],
})
person3_input = output.handoff.model_dump(mode="json")
```

## Engineering notes / assumptions
- All amounts are USD; the destination's local currency is metadata only. No exchange-rate conversion is performed.
- Attraction values are mock estimates from the provided JSON, not live ticket quotes.
- No hotel/transport market prices are present in the supplied dataset; the agent creates budget caps, not hotel or transport price recommendations.
- Hotel night count is approximated as `days - 1` (minimum one night) because a separate check-in/check-out or nights input was not supplied.
- If the destination is unknown, the system does not invent attractions or costs.
