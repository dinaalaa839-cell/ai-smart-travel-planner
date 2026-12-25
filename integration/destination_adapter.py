"""Adapter for running Person 1 Destination Agent."""

import json
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def run_destination_agent(
    city: str,
    preferences: str = "",
    use_llm: bool = False,
) -> dict:
    """Run the original Destination Agent in an isolated process."""

    request = {
        "city": city,
        "preferences": preferences,
        "use_llm": use_llm,
    }

    agent_code = """
import json
import sys
from agents.destination_agent import research_destination

request = json.load(sys.stdin)

result = research_destination(
    city=request["city"],
    preferences=request["preferences"],
    use_llm=request["use_llm"],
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
    check=True,)

    return json.loads(completed.stdout)