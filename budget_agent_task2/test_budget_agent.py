import pytest
from pydantic import ValidationError
from budget_agent import BudgetAgent
from schemas import BudgetAgentInput, BudgetStatus

@pytest.fixture
def agent():
    return BudgetAgent()

def test_allocations_sum_to_total(agent):
    result = agent.run({"destination":"paris", "total_budget_usd":1000,
                        "days":5, "preferences":[]})
    assert round(sum(x.amount_usd for x in result.allocations), 2) == 1000.00

def test_daily_budget_is_total_divided_by_days(agent):
    result = agent.run({"destination":"cairo", "total_budget_usd":900,
                        "days":3, "preferences":[]})
    assert result.daily_budget.total_budget_usd == 300.00
    assert result.handoff.food_budget_per_day == round(
        result.handoff.food_budget_total / 3, 2)

def test_status_over_budget_when_attractions_exceed_available_room(agent):
    result = agent.run({"destination":"london", "total_budget_usd":100,
                        "days":2, "preferences":["sightseeing"]})
    assert result.budget_status == BudgetStatus.OVER_BUDGET
    assert result.remaining_or_deficit_usd < 0

def test_zero_budget_is_explicit_warning(agent):
    result = agent.run({"destination":"paris", "total_budget_usd":0,
                        "days":4, "preferences":[]})
    assert result.budget_status == BudgetStatus.OVER_BUDGET

def test_negative_budget_rejected():
    with pytest.raises(ValidationError):
        BudgetAgentInput(destination="paris", total_budget_usd=-1, days=3)

@pytest.mark.parametrize("days", [0, -2])
def test_non_positive_days_rejected(days):
    with pytest.raises(ValidationError):
        BudgetAgentInput(destination="paris", total_budget_usd=100, days=days)

def test_unknown_destination_fallback(agent):
    result = agent.run({"destination":"unknown_city", "total_budget_usd":500,
                        "days":4, "preferences":["backpacker"]})
    assert result.country is None
    assert result.estimated_attractions_cost_usd == 0
    assert any("not found" in tip for tip in result.money_saving_tips)

def test_node_returns_partial_update_without_replacing_other_state():
    from budget_agent import budget_agent_node
    update = budget_agent_node({"destination":"paris", "total_budget_usd":700,
                                "days":4, "preferences":[]})
    assert "budget_agent_output" in update
    assert len(update) == 1


def test_save_outputs_creates_both_json_files(agent, tmp_path):
    import json

    result = agent.run({"destination": "paris", "total_budget_usd": 800,
                        "days": 4, "preferences": ["budget"]})
    paths = agent.save_outputs(result, tmp_path / "outputs")

    assert paths["budget_output"].exists()
    assert paths["person3_handoff"].exists()
    full = json.loads(paths["budget_output"].read_text(encoding="utf-8"))
    handoff = json.loads(paths["person3_handoff"].read_text(encoding="utf-8"))
    assert full["destination"] == "paris"
    assert handoff["max_hotel_budget_total"] == result.handoff.max_hotel_budget_total
