"""Works the sample claims kept for when a live run is slow or fails, with the published agents, and writes what they
did to data\\prepared-claims.json. About a third of a US cent. Run it again after the agents or the checklist rules
change: a fast check says when. Nothing is written to the demo's data or created in Azure.

Run from the repository folder, after `azd env refresh` and `azd auth login`:
    .venv\\Scripts\\python.exe scripts\\prepare_claims.py
"""

import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app import model_use, prepared  # noqa: E402
from app.agents import team  # noqa: E402
from app.settings import azure_credential  # noqa: E402

# Ready for a decision, one of each urgency (destroyed, unlivable, standard), and none with a phone view.
CLAIMS = ("CS-2026-00432", "CS-2026-00448", "CS-2026-00446")


def azd_env() -> dict[str, str]:
    """The environment, with azd's saved values added unless the model's settings are there already."""
    if os.environ.get("FOUNDRY_PROJECT_ENDPOINT"):
        return dict(os.environ)
    command = ["azd", "env", "get-values", "--output", "json"]
    return {**os.environ, **json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout)}


async def main() -> None:
    env = azd_env()
    crew = team.connect(env["FOUNDRY_PROJECT_ENDPOINT"], env["FOUNDRY_MODEL"], azure_credential(env))
    # Counts each model call as the hosted app does for its daily limit, to compare with the log.
    use = model_use.ModelUse(None, lambda: datetime.now(timezone.utc))
    model_use.current.set(use)

    claims = []
    for claim_id in CLAIMS:
        claim = await prepared.work_before_demo(claim_id, crew)
        claims.append(claim)
        print(f"\n{claim_id}: {claim['checklist']['ready_for_decision']} ready, "
              f"{claim['checklist']['labels']}, amount {claim['checklist']['recommended_amount']}")
        for step in claim["agent_log"]:
            print(f"  {step['step']}. {step['agent']} ({step['decided_by']}): {step['action']}, "
                  f"${step['cost_usd']:.5f}. {step.get('came_back') or step.get('reason', '')}")

    logged = sum(step["cost_usd"] for claim in claims for step in claim["agent_log"])
    print(f"\nModel use: ${logged:.5f} in the agents' log, ${use.spent_today():.5f} counted for the daily limit.")
    data = {
        "note": "Made-up data. Claims the ClaimSurge agents worked before the demo, written by "
                "scripts/prepare_claims.py from their runs. Not edited by hand.",
        "model": env["FOUNDRY_MODEL"],
        "claims": claims,
    }
    prepared.PREPARED.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"Written to {prepared.PREPARED.name}.")


asyncio.run(main())
