"""Scores the checklist and its labels against the 20 benchmark claims with the real evidence agent. About $0.01 a
run.

Run from the repository root, after `azd up` (or `azd env refresh`) and `azd auth login`:
    .venv\\Scripts\\python.exe -m tests.model.score_checklist
    .venv\\Scripts\\python.exe -m tests.model.score_checklist --runs 3
    .venv\\Scripts\\python.exe -m tests.model.score_checklist CS-2026-00417 CS-2026-00444

With all 20 claims it writes docs\\evaluation\\checklist-results.json, or the file --out names. With some, it prints
their checklists. It needs the agent published: `azd hooks run predeploy`. Only this check reads
data\\benchmark-expected.json. The app never does.
"""

import argparse
import asyncio
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

from app import cases, sample_data
from app.agents.evidence import EvidenceAgent
from app.checklist import CONDITIONS
from app.checklist_run import fill_checklist
from app.connector import in_memory
from app.settings import azure_credential
from app.store import working_store
from tests.sample_answers import confirm

ROOT = Path(__file__).parents[2]
EXPECTED = ROOT / "data" / "benchmark-expected.json"
RESULTS = ROOT / "docs" / "evaluation" / "checklist-results.json"
TOKENS_A_MINUTE = 40_000  # well under the deployment's limit, so no call waits for a retry
# Besides the five conditions: the amount recommended, the estimate lines the price list flags, and the labels
# (capability 5) with what's ready to decide, which orders the queue.
AMOUNT_ROWS = {"recommended_amount": "Recommended amount", "lines_over_price_list": "Lines well above the price list"}
LABEL_ROWS = {"urgency": "Urgency label", "evidence": "Evidence label", "ready_for_decision": "Ready to decide"}
ROWS = (*CONDITIONS, *AMOUNT_ROWS, *LABEL_ROWS)


def azd_env() -> dict[str, str]:
    """The settings the model checks need, from azd, unless they're set already (a folder with no azd settings)."""
    if os.environ.get("FOUNDRY_PROJECT_ENDPOINT"):
        return dict(os.environ)
    command = ["azd", "env", "get-values", "--output", "json"]
    return {**os.environ, **json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout)}


async def run_once(claim_ids: list[str], agent: EvidenceAgent) -> dict[str, dict]:
    claims, store = in_memory(), working_store.in_memory()
    sample_data.load(claims)
    cases.open_cases(claims, store)
    for claim_id in claim_ids:
        confirm(claims, store, claim_id)
    return await run_once_on(claims, store, claim_ids, agent)


async def run_once_on(claims, store, claim_ids: list[str], agent: EvidenceAgent) -> dict[str, dict]:
    """Reads each claim, already confirmed, keeping well under the deployment's token limit."""
    results, next_start = {}, 0.0
    for claim_id in claim_ids:
        await asyncio.sleep(max(0, next_start - time.monotonic()))
        start = time.monotonic()
        checklist = await fill_checklist(claim_id, store, agent)
        entry = store.case(claim_id)["agent_log"][-1]
        tokens = entry.get("input_tokens", 0) + entry.get("output_tokens", 0)
        next_start = start + tokens * 60 / TOKENS_A_MINUTE
        results[claim_id] = {"checklist": checklist, "log": entry}
        print(f"  {claim_id}: {entry['outcome']}, {entry.get('seconds', 0):.1f} s, ${entry['cost_usd']:.5f}",
              flush=True)
    return results


def answer(checklist: dict, row: str):
    if row in AMOUNT_ROWS or row == "ready_for_decision":
        return checklist[row]
    if row in LABEL_ROWS:
        return checklist["labels"][row]
    return next(c["status"] for c in checklist["conditions"] if c["id"] == row)


def wanted(expected: dict, row: str):
    if row == "lines_over_price_list":
        return sorted(expected[row])
    return expected["conditions"][row] if row in CONDITIONS else expected[row]


def title(row: str) -> str:
    return AMOUNT_ROWS.get(row) or LABEL_ROWS.get(row) or CONDITIONS[row][0]


def misses(results: dict, expected: dict) -> list[dict]:
    return [
        {"claim_id": claim_id, "row": row, "expected": wanted(expected[claim_id], row),
         "got": answer(result["checklist"], row)}
        for claim_id, result in results.items()
        for row in ROWS
        if answer(result["checklist"], row) != wanted(expected[claim_id], row)
    ]


def reasons(result: dict, row: str) -> list[str]:
    """Why the app answered as it did: what the agent saw for urgency, else the evidence behind the conditions."""
    if row == "urgency":
        seen = (result["log"].get("findings") or {}).get("dwelling", {})
        return [f"The evidence agent read the house as {seen.get('damage')}: {seen.get('seen')}"]
    if row not in CONDITIONS and row not in LABEL_ROWS:
        return []
    conditions = result["checklist"]["conditions"]
    behind = [c for c in conditions if (c["id"] == row if row in CONDITIONS else c["status"] != "established")]
    return [f"{c['title']}, {c['status']}. {item['source']}: {item['detail']}"
            for c in behind for item in c["evidence"]]


def report(runs: list[dict], expected: dict) -> None:
    claim_count = len(runs[0])
    all_misses = [misses(run, expected) for run in runs]
    print(f"\n| Condition | " + " | ".join(f"Run {n}" for n in range(1, len(runs) + 1)) + " |")
    print("| --- |" + " --- |" * len(runs))
    for row in ROWS:
        cells = [f"{claim_count - sum(m['row'] == row for m in missed)} of {claim_count}" for missed in all_misses]
        print(f"| {title(row)} | " + " | ".join(cells) + " |")
    both = [
        claim_count - len({m["claim_id"] for m in missed if m["row"] in ("urgency", "evidence")})
        for missed in all_misses
    ]
    print(f"| **Both labels right** | " + " | ".join(f"**{n} of {claim_count}**" for n in both) + " |")

    seen: dict[tuple, list] = {}
    for n, (run, missed) in enumerate(zip(runs, all_misses), 1):
        for miss in missed:
            seen.setdefault((miss["claim_id"], miss["row"], str(miss["got"])), []).append(n)
    print("\nEvery miss:" if seen else "\nNo misses.")
    for (claim_id, row, got), in_runs in sorted(seen.items()):
        print(f"- {claim_id}, {title(row)}: expected {wanted(expected[claim_id], row)}, got {got} "
              f"(run {', '.join(map(str, in_runs))} of {len(runs)})")
        for line in reasons(runs[in_runs[0] - 1][claim_id], row):
            print(f"    {line}")

    logs = [result["log"] for run in runs for result in run.values()]
    called = [entry for entry in logs if "seconds" in entry]
    print(f"\n{len(logs)} checklists, {len(called)} model calls, "
          f"{sum(1 for e in logs if e['outcome'].startswith('No answer'))} without an answer. "
          f"Median {statistics.median(e['seconds'] for e in called):.1f} s a call, "
          f"slowest {max(e['seconds'] for e in called):.1f} s. "
          f"Cost ${sum(e['cost_usd'] for e in logs):.4f} in all, ${sum(e['cost_usd'] for e in logs) / len(logs):.5f} "
          "a claim.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("claims", nargs="*", help="just these claims")
    parser.add_argument("--runs", type=int, default=1, help="times to score, to see if answers stay the same")
    parser.add_argument("--out", type=Path, default=RESULTS, help="where to write the results of all 20 claims")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    env = azd_env()
    expected = {c["claim_id"]: c for c in json.loads(EXPECTED.read_text(encoding="utf-8"))["claims"]}
    claim_ids = args.claims or list(expected)
    agent = EvidenceAgent(env["FOUNDRY_PROJECT_ENDPOINT"], env["FOUNDRY_MODEL"], azure_credential(env))

    async def run_all():
        runs = []
        for n in range(1, args.runs + 1):
            print(f"Run {n} of {args.runs}", flush=True)
            runs.append(await run_once(claim_ids, agent))
        return runs

    runs = asyncio.run(run_all())
    if args.claims:
        for claim_id, result in runs[-1].items():
            print(f"\n{claim_id}\n{json.dumps(result['checklist'], indent=1, ensure_ascii=False)}")
    report(runs, expected)
    if args.claims:
        return
    args.out.write_text(json.dumps({
        "note": "Made-up claims, records and pictures. Scored against data/benchmark-expected.json.",
        "date": time.strftime("%Y-%m-%d"),
        "model": env["FOUNDRY_MODEL"],
        "runs": [{"claims": {claim_id: kept(result) for claim_id, result in run.items()},
                  "misses": misses(run, expected)} for run in runs],
    }, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nWritten to {args.out}")


def kept(result: dict) -> dict:
    """What the results file keeps for each claim: the statuses, amounts and labels, the agent's answer and cost."""
    log, checklist = result["log"], result["checklist"]
    return {
        "statuses": log["statuses"],
        **{row: checklist[row] for row in (*AMOUNT_ROWS, "labels", "ready_for_decision")},
        **{key: log.get(key) for key in (
            "agent_version", "seconds", "input_tokens", "output_tokens", "cost_usd", "outcome", "findings")},
    }


if __name__ == "__main__":
    main()
