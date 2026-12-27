"""Works sample claims with the published agents and prints each claim's logged steps. About $0.001 a claim.

Run from the repository root, after `azd env refresh`, `azd auth login` and `azd hooks run predeploy`:
    .venv\\Scripts\\python.exe -m tests.model.work_claims CS-2026-00435 CS-2026-00440
    .venv\\Scripts\\python.exe -m tests.model.work_claims CS-2026-00435 CS-2026-00440 --runs 3
    .venv\\Scripts\\python.exe -m tests.model.work_claims CS-2026-00435 --fail-evidence

The claims are held in memory, so the demo's data isn't touched. Each sample policyholder answers as their
sample claim says, through the app's own code. It first prints each agent's tools as Foundry holds them, and
writes the logs to test-results\\claim-runs.json.
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from azure.ai.projects import AIProjectClient

from app import cases, claim_run, sample_data
from app.agents import publish, team
from app.agents.evidence import Reading
from app.connector import in_memory
from app.settings import azure_credential
from app.store import working_store
from tests.model.score_checklist import TOKENS_A_MINUTE, azd_env
from tests.sample_answers import confirm

OUTPUT = Path(__file__).parents[2] / "test-results" / "claim-runs.json"


class NoAnswer:
    """Stands in for the evidence agent to see what the coordinator does when it fails."""

    def __init__(self, model: str):
        self.model = model

    async def read(self, claim):
        return Reading(None, None, self.model, 0.0, {}, "TimeoutError: made up for this check")


def permissions(endpoint: str, model: str, credential) -> None:
    project = AIProjectClient(endpoint=endpoint, credential=credential)
    print("Each agent's tools, as Foundry holds the version the app uses:")
    for agent in team.AGENTS:
        version = publish.published_version(project, agent.NAME, agent.definition(model))
        if version is None:
            raise SystemExit(f"{agent.NAME} isn't published from this code. Run: azd hooks run predeploy")
        tools = project.agents.get_version(agent.NAME, version).definition.tools or []
        print(f"  {agent.NAME}, version {version}: {', '.join(tool.name for tool in tools) or 'no tools'}")


async def work(claim_id: str, crew: team.Team) -> dict:
    claims, store = in_memory(), working_store.in_memory()
    sample_data.load(claims)
    cases.open_cases(claims, store)
    if claim_id in sample_data.claim_numbers().values():  # other homes haven't answered
        confirm(claims, store, claim_id)
    start = time.perf_counter()
    steps = await claim_run.work_claim(claim_id, store, crew)
    return {"claim_id": claim_id, "seconds": round(time.perf_counter() - start, 1), "steps": steps,
            "cost_usd": round(sum(step["cost_usd"] for step in steps), 6),
            "checklist": store.case(claim_id)["checklist"], "messages": store.case(claim_id)["messages"][1:]}


def show(result: dict) -> None:
    print(f"\n{result['claim_id']}: {len(result['steps'])} steps, {result['seconds']} s, ${result['cost_usd']:.5f}")
    for step in result["steps"]:
        print(f"  {step['step']}. {step['agent']} ({step['decided_by']}): {step['action']}  "
              f"[{step.get('seconds', 0):.1f} s, ${step['cost_usd']:.5f}]")
        for label, key in (("asked", "asked"), ("why", "reason"), ("back", "came_back")):
            if step.get(key):
                print(f"       {label}: {step[key]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("claims", nargs="+", help="sample claims, such as CS-2026-00435")
    parser.add_argument("--runs", type=int, default=1, help="times to work each claim, to see if choices hold")
    parser.add_argument("--fail-evidence", action="store_true", help="make the evidence agent give no answer")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    env = azd_env()
    endpoint, model, credential = env["FOUNDRY_PROJECT_ENDPOINT"], env["FOUNDRY_MODEL"], azure_credential(env)
    permissions(endpoint, model, credential)
    crew = team.connect(endpoint, model, credential)
    if args.fail_evidence:
        crew.evidence = NoAnswer(model)

    async def run_all():
        results, next_start = [], 0.0
        for n in range(1, args.runs + 1):
            for claim_id in args.claims:
                await asyncio.sleep(max(0, next_start - time.monotonic()))
                start = time.monotonic()
                result = await work(claim_id, crew)
                tokens = sum(s.get("input_tokens", 0) + s.get("output_tokens", 0) for s in result["steps"])
                next_start = start + tokens * 60 / TOKENS_A_MINUTE
                results.append({"run": n, **result})
                show(result)
        return results

    results = asyncio.run(run_all())
    print("\nSpecialists called, in order:")
    for result in results:
        called = [s["agent"] for s in result["steps"] if s["agent"] in ("evidence", "policyholder_assistant")]
        print(f"  run {result['run']} {result['claim_id']}: {' then '.join(called) or 'none'} "
              f"({result['seconds']} s, ${result['cost_usd']:.5f})")
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\nThe full logs are in {OUTPUT.relative_to(OUTPUT.parents[1])}")


if __name__ == "__main__":
    main()
