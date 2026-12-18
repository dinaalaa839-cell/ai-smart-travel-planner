
"""Adapter for running Person 3 Hotel & Transport Agent."""

import json
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def run_hotel_transport_agent(
    city: str,
    budget_handoff: dict,
    destination: dict | None = None,
) -> dict:
    """Run Person 3 agent in an isolated Python process."""

    request = {
        "city": city,
        "budget_handoff": budget_handoff,
        "destination": destination,
    }

    agent_code = """
import json
import sys

from schemas.destination import DestinationData
from agents.hotel_transport_agent import find_stay_and_transport

request = json.load(sys.stdin)

destination_data = (
    DestinationData.model_validate(request["destination"])
    if request["destination"] is not None
    else None
)

result = find_stay_and_transport(
    city=request["city"],
    budget_handoff=request["budget_handoff"],
    destination=destination_data,
)

print(json.dumps(result.model_dump(mode="json"), ensure_ascii=False))
"""

    completed = subprocess.run(
        [sys.executable, "-X", "utf8", "-c", agent_code],
        cwd=str(PROJECT_ROOT),
        input=json.dumps(request, ensure_ascii=False),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )

    return json.loads(completed.stdout)
