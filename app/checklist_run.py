"""Works one claim's checklist: gathers the records, has the evidence agent read what was sent, applies the
rules, and logs the run with its reason and cost on the case."""

import logging
import uuid
from collections.abc import Callable
from datetime import datetime, timezone

from app import checklist, hold
from app.claim_file import claim_file, inputs_read
from app.store.working_store import WorkingStore

log = logging.getLogger(__name__)

REASON = "Read the pictures, photos, estimate and uploads for the claim's checklist."


async def fill_checklist(
    case_id: str, store: WorkingStore, reader, as_step: Callable[[dict, dict], dict] | None = None
) -> dict:
    """Fills the case's checklist. `reader` is the evidence agent (app/agents/evidence.py). The log says a rule decided
    the run, unless `as_step` says otherwise: it gets the log entry and the checklist, and returns the fields that make
    the entry a step of a coordinator's run, so the step is complete when it is first saved."""
    case = store.case(case_id)
    claim = claim_file(case)
    entry = {
        "run_id": uuid.uuid4().hex,
        "agent": "evidence",
        "decided_by": "rule",
        "action": "read_evidence",
        "reason": REASON,
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "inputs": inputs_read(case),  # what was read, so nothing is paid for twice
    }
    findings, no_reading = None, "Nothing has been received to read."
    if claim.has_something_to_read():
        reading = await reader.read(claim)
        entry.update(reading.log())
        findings, no_reading = reading.findings, "The evidence agent gave no answer. See the log."
    else:
        entry.update(outcome="No model call: nothing had been received to read.", cost_usd=0)
    result = checklist.build(claim, findings, no_reading)
    entry["statuses"] = {condition["id"]: condition["status"] for condition in result["conditions"]}
    if as_step:
        entry.update(as_step(entry, result))

    case = store.case(case_id)  # read again, so nothing saved while the agent was working is lost
    result = hold.applied(result, case)
    case["checklist"] = result
    case["agent_log"] = [*case.get("agent_log", []), entry]
    store.save_case(case)
    log.info("Checklist for %s: %s, $%.6f", case_id, entry["outcome"], entry["cost_usd"])
    return result
