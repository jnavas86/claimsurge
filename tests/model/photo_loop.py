"""Runs the photo request loop on CS-2026-00440 with the published agents, through the app's own addresses, and prints
each logged step with its time and cost. About $0.002. With --demo-control, the demo control first works every sample
claim, side by side, and is timed, with any rate-limit retries counted: about $0.02.

Run from the repository root, after `azd env refresh`, `azd auth login` and `azd hooks run predeploy`:
    .venv\\Scripts\\python.exe -m tests.model.photo_loop
    .venv\\Scripts\\python.exe -m tests.model.photo_loop --demo-control

The claims are held in memory, so the demo's data isn't touched. The steps are also written to
test-results\\photo-loop.json.
"""

import argparse
import json
import logging
import os
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

from fastapi.testclient import TestClient

from app.connector import in_memory
from app.main import create_app
from app.store import working_store

CASE = "CS-2026-00440"  # Lucia Ibarra's: the estimate charges for two windows no picture shows
LUCIA = {"x-claimsurge-person": "policyholder-lucia"}
OUTPUT = Path(__file__).parents[2] / "test-results" / "photo-loop.json"


class Retries(logging.Handler):
    """Counts the model calls the OpenAI client had to send again, and the answers' HTTP statuses (429 is "too many
    requests")."""

    count = 0
    statuses: Counter = Counter()

    def emit(self, record):
        try:
            if str(record.msg).startswith("Retrying request"):
                Retries.count += 1
            elif str(record.msg) == "HTTP Response: %s %i":
                Retries.statuses[record.args[1]] += 1
        except Exception:  # a change in the client's messages must never break a model call
            self.handleError(record)


def settled(client) -> dict:
    """Lucia Ibarra's phone view once the agents have stopped, waiting as the phone does."""
    while client.get("/api/policyholder/working", headers=LUCIA).json()["working"]:
        time.sleep(1)
    return client.get("/api/policyholder", headers=LUCIA).json()["case"]


def demo_control(client, store) -> None:
    start, after, worked, unanswered = time.perf_counter(), "", 0, []
    while claim := client.post("/api/demo/sample-answers", params={"after": after}).json()["claim"]:
        after, worked = claim["case_id"], worked + 1
        print(f"  {time.perf_counter() - start:6.1f} s  {claim['case_id']}{'' if claim['answered'] else '  NO ANSWER'}")
        if not claim["answered"]:
            unanswered.append(claim["case_id"])
    total = client.get("/api/demo/sample-answers").json()
    print(f"Demo control: {worked} claims in {time.perf_counter() - start:.0f} s, {len(unanswered)} without an "
          f"answer, {Retries.count} model calls sent again, HTTP statuses {dict(Retries.statuses)}, "
          f"${total['cost_usd']:.4f} in all.")
    for case_id in unanswered:
        for entry in store.case(case_id).get("agent_log", []):
            if str(entry.get("outcome", "")).startswith("No answer"):
                print(f"  {case_id} {entry['agent']}: {entry['outcome'][:300]}")


def show(entries: list[dict]) -> None:
    for entry in entries:
        print(f"  {entry['agent']:<22} {entry.get('action', 'read_evidence'):<26} "
              f"{entry.get('seconds', 0):5.1f} s  ${entry['cost_usd']:.5f}")
        for key in ("started_by", "asked", "came_back") if entry["agent"] != "coordinator" else ("asked", "reason"):
            if entry.get(key):
                print(f"       {key}: {entry[key]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--demo-control", action="store_true", help="first have the demo control work every claim")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if not os.environ.get("FOUNDRY_PROJECT_ENDPOINT"):
        saved = subprocess.run(["azd", "env", "get-values", "--output", "json"], capture_output=True, text=True,
                               check=True)
        os.environ.update(json.loads(saved.stdout))
    retries = logging.getLogger("openai._base_client")
    retries.setLevel(logging.DEBUG)  # the statuses are only in debug messages, which go nowhere else
    retries.propagate = False
    retries.addHandler(Retries())

    claims, store = in_memory(), working_store.in_memory()
    with TestClient(create_app(True, claims=claims, store=store),
                    headers={"x-claimsurge-person": "supervisor"}) as client:
        client.post("/api/storm")
        waits = {}
        if args.demo_control:
            print("The demo control:")
            demo_control(client, store)
        else:
            start = time.perf_counter()
            sent = {"damaged": True, "livable": True, "photos": ["photo_roof"]}
            client.post("/api/policyholder/answer", json=sent, headers=LUCIA).raise_for_status()
            settled(client)
            waits["from filing to the request"] = time.perf_counter() - start

        mine = settled(client)
        if not mine["request"]:
            raise SystemExit(f"No photos were asked for. The log: {store.case(CASE).get('agent_log')}")
        print(f"\nOn Lucia Ibarra's phone: {mine['request']['text']}")
        start = time.perf_counter()
        wanted = [photo["name"] for photo in mine["request"]["photos"]]
        client.post("/api/policyholder/photos", json={"photos": wanted}, headers=LUCIA).raise_for_status()
        settled(client)
        waits["from sending the photos to the updated checklist"] = time.perf_counter() - start

        case = store.case(CASE)
        result, log = case["checklist"], case["agent_log"]
        print(f"\n{CASE}, every logged step:")
        show(log)
        print("\nThe checklist now: " + ", ".join(f"{c['title'].lower()} {c['status']}" for c in result["conditions"]))
        print(f"Evidence {result['labels']['evidence']}, ready: {result['ready_for_decision']}, recommended "
              f"{result['recommended_amount']} ({result['amount_source']})")
        cost = sum(entry["cost_usd"] for entry in log)
        print("\n" + "".join(f"Waited {seconds:.1f} s {what}. " for what, seconds in waits.items()))
        print(f"The claim's whole loop: {sum(e.get('seconds', 0) for e in log):.1f} s of model calls, ${cost:.5f}, "
              f"{Retries.count} model calls sent again.")
        OUTPUT.parent.mkdir(exist_ok=True)
        OUTPUT.write_text(json.dumps({"waits": waits, "log": log, "checklist": result, "messages": case["messages"],
                                      "evidence_orders": case.get("evidence_orders", [])},
                                     indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
