"""Has the supervisor's demo control work one sample claim with the published evidence agent, inside the web app with
its own identity, without a key. About $0.001. It works on a case held in memory, so the demo's data isn't touched.

check-azure.ps1 runs it on the web app. It prints one line that starts with OK or ERROR.
"""

import asyncio
import os
import subprocess
import sys
from pathlib import Path

CLAIM = "CS-2026-00435"  # made up: an estimate, two photos and aerial pictures


def run_in_web_app() -> None:
    """Runs this file again with the running app's Python, folder and settings, so the app's identity is used."""
    for process in Path("/proc").glob("[0-9]*"):
        try:
            command = (process / "cmdline").read_bytes().decode().split("\0")
            if "app.main:app" not in command:
                continue
            settings = (process / "environ").read_bytes().decode().split("\0")
            env = dict(item.split("=", 1) for item in settings if "=" in item)
            folder = os.readlink(process / "cwd")
        except OSError:
            continue
        subprocess.run([command[0], __file__, "--in-app"], cwd=folder, env={**env, "PYTHONPATH": folder}, timeout=110)
        return
    print("ERROR no running app server found")


def check() -> str:
    sys.path.append(str(Path(__file__).resolve().parents[1]))  # the repository, when run from scripts\
    from app import cases, demo_answers, sample_data
    from app.agents.evidence import EvidenceAgent
    from app.connector import in_memory
    from app.settings import azure_credential
    from app.store import working_store

    claims, store = in_memory(), working_store.in_memory()
    sample_data.load(claims)
    cases.open_cases(claims, store)
    agent = EvidenceAgent(os.environ["FOUNDRY_PROJECT_ENDPOINT"], os.environ["FOUNDRY_MODEL"], azure_credential())
    # As the supervisor's demo control does: it plays the sample policyholder's answer, then checks the claim.
    answered = asyncio.run(demo_answers.work_on(claims, store, agent, store.case(CLAIM)))
    case = store.case(CLAIM)
    result, run = case["checklist"], case["agent_log"][-1]
    if not answered or len(result["conditions"]) != 5 or not run["cost_usd"] > 0:
        raise RuntimeError(run["outcome"])
    if not case["answer"]["simulated"]:
        raise RuntimeError("the played answer isn't marked as simulated")
    statuses = ", ".join(f"{c['id']} {c['status']}" for c in result["conditions"])
    labels = f"{result['labels']['urgency']}, evidence {result['labels']['evidence']}"
    return f"{CLAIM}, agent version {run['agent_version']}, ${run['cost_usd']:.5f}: {statuses}; {labels}"


if os.environ.get("WEBSITE_SITE_NAME") and "--in-app" not in sys.argv:
    run_in_web_app()
else:
    try:
        print(f"OK {check()}")
    except Exception as error:
        print(f"ERROR {type(error).__name__}: {' '.join(str(error).split())}"[:600])
