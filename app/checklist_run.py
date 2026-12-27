"""Works one claim's checklist: gathers the records, has the evidence agent read what was sent, applies the
rules, and logs the run with its reason and cost on the case."""

import logging
import uuid
from datetime import datetime, timezone

from app import checklist
from app.claim_file import claim_file
from app.store.working_store import WorkingStore

log = logging.getLogger(__name__)

REASON = "Read the pictures, photos, estimate and uploads for the claim's checklist."


async def fill_checklist(case_id: str, store: WorkingStore, reader) -> dict:
    """Fills the case's checklist. `reader` is the evidence agent (app/agents/evidence.py)."""
    claim = claim_file(store.case(case_id))
    entry = {
        "run_id": uuid.uuid4().hex,
        "agent": "evidence",
        "reason": REASON,
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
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

    case = store.case(case_id)  # read again, so nothing saved while the agent was working is lost
    case["checklist"] = result
    case["agent_log"] = [*case.get("agent_log", []), entry]
    store.update_case(case)
    log.info("Checklist for %s: %s, $%.6f", case_id, entry["outcome"], entry["cost_usd"])
    return result
