"""Scores the check with the fraud check (capability 8) against the 20 benchmark claims' `with_fraud_check` outcomes,
with the real agents: the evidence agent reads each claim, then the claims are compared in case number order, as they'd
arrive. A made-up look-alike with an ordinary explanation is judged too, and the last run measures what a flagged claim
costs the free plan. The pattern was planted, so this is not a blind test. About $0.02 a run.

Run from the repository root, after `azd env refresh` and `azd auth login`:
    .venv\\Scripts\\python.exe -m tests.model.score_fraud --runs 3

It writes docs\\evaluation\\fraud-results.json. It needs the agents published: `azd hooks run predeploy`. Only this
check reads data\\benchmark-expected.json. The app never does.
"""

import argparse
import asyncio
import json
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from app import cases, hold, sample_data, siu_review
from app.agents import team
from app.main import create_app
from app.settings import azure_credential
from app.store import working_store
from app.connector import in_memory
from tests.model import score_checklist
from tests.sample_answers import confirm

ROOT = Path(__file__).parents[2]
RESULTS = ROOT / "docs" / "evaluation" / "fraud-results.json"
# Two homes of the same size with the same damage, each charged what fits it: an ordinary explanation.
LOOK_ALIKE = [
    {"roof_sqft": 2800, "charged_sqft": 2800, "total": total, "signed_date": "2026-10-11",
     "dwelling": {"damage": "major", "seen": "Most of the shingles are gone on both slopes, with decking exposed."},
     "photos": [{"name": "photo_roof", "seen": "Both roof slopes stripped to the decking.",
                 "shows_storm_damage": True}]}
    for total in (20150, 20230)
]


def with_fraud_check(expected: dict) -> dict:
    """The answer key's outcome once the fraud check has run."""
    check = expected.get("with_fraud_check")
    if not check:
        return expected
    return {**expected, "evidence": check["evidence"], "ready_for_decision": check["ready_for_decision"],
            "conditions": {**expected["conditions"], "nothing_looks_wrong": check["nothing_looks_wrong"]}}


def size_of(client: TestClient, path: str, person: str) -> int:
    """The bytes an answer sends, compressed as the app compresses it."""
    reply = client.get(path, headers={"x-claimsurge-person": person, "accept-encoding": "gzip"})
    assert reply.status_code == 200, f"{path}: {reply.status_code}"
    return reply.num_bytes_downloaded


def measure(claims, store) -> dict:
    """What the screens send for a flagged claim, from the app in memory."""
    with tempfile.TemporaryDirectory() as screens, TestClient(create_app(True, Path(screens), claims, store)) as client:
        [review] = client.get("/api/reviews", headers={"x-claimsurge-person": "siu"}).json()
        pictures = [picture["url"] for claim in review["claims"] for picture in [*claim["pictures"], *claim["photos"]]]
        return {
            "investigator_screen_bytes": size_of(client, "/api/reviews", "siu"),
            "investigator_pictures": len(pictures),
            "investigator_picture_bytes": sum(size_of(client, f"{url}&width=344", "siu") for url in pictures),
            "claim_view_bytes": size_of(client, "/api/cases/CS-2026-00445", "adjuster"),
            "claims_list_bytes": size_of(client, "/api/cases", "adjuster"),
        }


async def run_once(crew: team.Team, measured: bool) -> dict:
    claims, store = in_memory(), working_store.in_memory()
    sample_data.load(claims)
    cases.open_cases(claims, store)
    ids = [claim["claim_id"] for claim in sorted(sample_data.sample_claims().values(), key=lambda c: c["claim_id"])]
    for claim_id in ids:
        confirm(claims, store, claim_id)
    reading = await score_checklist.run_once_on(claims, store, ids, crew.evidence)
    before = None
    if measured:
        with tempfile.TemporaryDirectory() as screens:
            with TestClient(create_app(True, Path(screens), claims, store)) as client:
                before = size_of(client, "/api/cases/CS-2026-00445", "adjuster")
    cpu, wall = 0.0, 0.0
    for claim_id in ids:
        start_cpu, start = time.process_time(), time.perf_counter()
        await siu_review.compare(claim_id, store, crew, lambda: datetime.now(timezone.utc))
        cpu += time.process_time() - start_cpu
        wall += time.perf_counter() - start

    results = {claim_id: {"checklist": store.case(claim_id)["checklist"], "log": reading[claim_id]["log"]}
               for claim_id in ids}
    added = [entry for claim_id in ids for entry in store.case(claim_id)["agent_log"]
             if entry["agent"] in ("comparison", "policyholder_assistant")]
    run = {
        "results": results,
        "flagged": [claim_id for claim_id in ids if hold.status(store.case(claim_id))],
        "reviews": [{key: review[key] for key in ("claims", "evidence", "reason", "judged")}
                    for review in store.reviews()],
        "judgments": [{key: entry.get(key) for key in
                       ("action", "reason", "seconds", "cost_usd", "input_tokens", "output_tokens", "outcome",
                        "agent_version")} for entry in added if entry["agent"] == "comparison"],
        "messages": [{"claim_id": claim_id, "words": message["paragraphs"][1]}
                     for claim_id in ids for message in store.case(claim_id)["messages"] if "siu_review" in message],
        "message_cost_usd": sum(e["cost_usd"] for e in added if e["agent"] == "policyholder_assistant"),
        "compare_cpu_seconds": round(cpu, 3),
        "compare_seconds": round(wall, 2),
    }
    judged = await crew.fraud.judge("Made-up Roofing Co.", LOOK_ALIKE)
    run["look_alike"] = {"verdict": judged.judgment and judged.judgment.verdict,
                         "reason": judged.judgment and judged.judgment.reason, "cost_usd": judged.log["cost_usd"],
                         "seconds": judged.log["seconds"]}
    if measured:
        try:
            run["free_plan"] = {"claim_view_bytes_before": before, **measure(claims, store)}
        except Exception as problem:  # never lose the paid runs to a measuring error
            run["free_plan"] = {"error": f"{type(problem).__name__}: {problem}"}
    return run


def report(runs: list[dict], expected: dict) -> None:
    score_checklist.report([run["results"] for run in runs], expected)
    wanted = sorted(claim_id for claim_id, each in expected.items() if each.get("with_fraud_check"))
    for n, run in enumerate(runs, 1):
        missed = sorted(set(wanted) - set(run["flagged"]))
        wrong = sorted(set(run["flagged"]) - set(wanted))
        print(f"\nRun {n}: flagged {', '.join(run['flagged']) or 'none'}. Missed: {', '.join(missed) or 'none'}. "
              f"Flagged wrongly: {', '.join(wrong) or 'none'}. Reviews: {len(run['reviews'])}.")
        for judgment in run["judgments"]:
            print(f"  Fraud agent: {judgment['action']}, {judgment['seconds']} s, ${judgment['cost_usd']:.5f}. "
                  f"{judgment['reason']}")
        print(f"  Look-alike: {run['look_alike']['verdict']} (expected no_review), {run['look_alike']['seconds']} s, "
              f"${run['look_alike']['cost_usd']:.5f}. {run['look_alike']['reason']}")
        print(f"  Second-estimate messages: ${run['message_cost_usd']:.5f}. Comparison: "
              f"{run['compare_seconds']} s of which {run['compare_cpu_seconds']} s of processor time.")
        for message in run["messages"]:
            print(f"    {message['claim_id']}: {message['words']}")
        if "free_plan" in run:
            print(f"  Free plan: {json.dumps(run['free_plan'])}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=int, default=1, help="times to score, to see if answers stay the same")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    env = score_checklist.azd_env()
    expected = {c["claim_id"]: with_fraud_check(c)
                for c in json.loads(score_checklist.EXPECTED.read_text(encoding="utf-8"))["claims"]}
    crew = team.connect(env["FOUNDRY_PROJECT_ENDPOINT"], env["FOUNDRY_MODEL"], azure_credential(env))

    async def run_all():
        runs = []
        for n in range(1, args.runs + 1):
            print(f"Run {n} of {args.runs}", flush=True)
            runs.append(await run_once(crew, measured=n == args.runs))
        return runs

    runs = asyncio.run(run_all())
    report(runs, expected)
    RESULTS.write_text(json.dumps({
        "note": "Made-up claims, records and pictures, with a planted pattern. Scored against "
                "data/benchmark-expected.json with each with_fraud_check applied.",
        "date": time.strftime("%Y-%m-%d"),
        "model": env["FOUNDRY_MODEL"],
        "runs": [{**{key: value for key, value in run.items() if key != "results"},
                  "claims": {claim_id: score_checklist.kept(result) for claim_id, result in run["results"].items()},
                  "misses": score_checklist.misses(run["results"], expected)} for run in runs],
    }, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nWritten to {RESULTS}")


if __name__ == "__main__":
    main()
