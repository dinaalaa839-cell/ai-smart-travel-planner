"""Adapter for running Person 2 Budget Agent without modifying their files."""

import json
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
BUDGET_AGENT_DIR = PROJECT_ROOT / "budget_agent_task2"


def run_budget_agent(
    destination: str,
    total_budget_usd: float,
    days: int,
    preferences=None,
    destination_info: dict | None = None,
) -> dict:
    """Run the original Budget Agent in an isolated Python process."""

    request = {
        "destination": destination,
        "total_budget_usd": total_budget_usd,
        "days": days,
        "preferences": preferences or [],
        "destination_info": destination_info,
    }

    agent_code = """
import json
import sys
from budget_agent import BudgetAgent

request = json.load(sys.stdin)
agent = BudgetAgent()
result = agent.run(request)

print(json.dumps(result.model_dump(mode="json"), ensure_ascii=False))
"""

    completed = subprocess.run(
        [sys.executable, "-c", agent_code],
        cwd=str(BUDGET_AGENT_DIR),
        input=json.dumps(request),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )

    return json.loads(completed.stdout)
