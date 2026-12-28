"""What the adjuster's decision view shows besides the case itself: the records behind its checklist (the ones
app/claim_file.py gives it), the photos the policyholder sent, and the agents' steps in plain words. It only reads.
"""

from datetime import datetime

from app import checklist, photos, sample_data, storm
from app.claim_file import claim_documents

AGENTS = {"rules": "Rules", "coordinator": "Coordinator", "evidence": "Evidence agent",
          "policyholder_assistant": "Policyholder assistant"}


def records(case: dict) -> dict:
    documents = claim_documents(case)
    estimate = documents.get("estimate_id")
    path = storm.load()
    return {
        "storm_record": {
            "name": path["name"],
            "category": path["category_at_landfall"],
            "landfall": path["landfall"],
            "reach_km": path["damage_half_width_km"],
        },
        "statement": documents.get("policyholder_statement") or None,
        "estimate": _estimate(sample_data.estimate(estimate), case["policy"]["hurricane_deductible"])
        if estimate else None,
        "uploads": documents.get("uploads", []),
        "photos": _photo_links(case),
        "messages": case.get("messages", []),  # a case stored by an earlier build may have none
    }


def _estimate(estimate: dict, deductible: float) -> dict:
    """The contractor's estimate with each line against the price list, as the checklist checks it."""
    price_list = sample_data.price_list()
    check = checklist.price_check(estimate, price_list, deductible)
    lines = [
        {
            **{key: line[key] for key in ("code", "description", "unit", "quantity", "unit_price", "line_total")},
            "list_high": price_list.get(line["code"], {}).get("high"),
            "well_above": line["code"] in check["well_above"],
        }
        for line in estimate["lines"]
    ]
    return {
        **{key: estimate[key] for key in ("contractor", "signed_date", "total")},
        "lines": lines,
        "counted_total": check["total"],
        "deductible": deductible,
        "after_deductible": check["amount"],
    }


def _photo_links(case: dict) -> list[dict]:
    """The photos the policyholder sent, each with its address. Like the aerial pictures' (app/api/cases.py), it
    says the adjuster is looking, since an <img> can't send a header."""
    address = f"/api/cases/{case['case_id']}/photos"
    return [
        {
            **photo,
            "url": f"{address}/{photo['name']}?v={photos.version(case['policy_id'], photo['name'])}&as=adjuster",
        }
        for photo in (case.get("answer") or {}).get("photos", [])
    ]


def steps(case: dict) -> list[dict]:
    """The case's log as the agents' steps: who, what, and how long into its run each one was."""
    shown, run, began = [], None, None
    for entry in case.get("agent_log", []):
        at = entry.get("at") or entry["started_at"]
        key = entry.get("work_id") or entry.get("run_id")
        if key != run:
            run, began = key, at
        shown.append({
            "who": AGENTS[entry["agent"]],
            "what": _what(entry),
            "run": run,
            "run_started": began,
            "after_s": int((datetime.fromisoformat(at) - datetime.fromisoformat(began)).total_seconds()),
            "seconds": entry.get("seconds", 0),
            "cost_usd": entry.get("cost_usd", 0),
        })
    return shown


def _what(entry: dict) -> str:
    agent, action = entry["agent"], entry.get("action")
    failed = str(entry.get("outcome", "")).startswith("No answer")
    if agent == "rules":
        if action == "read_records":
            return " ".join(filter(None, [entry.get("started_by"), "Filled the checklist from the claim’s records."]))
        if action == "mark_unsure":
            return f"{entry['reason']} Marked unsure."
        return f"Stopped a step. {entry['reason']}" if action == "refuse" else entry["reason"]
    if agent == "coordinator":
        if failed:
            return "Gave no answer, so it stopped."
        if action == "stop":  # its own words, unless it gave none
            return "Stopped." if entry["reason"] == entry["outcome"] else entry["reason"]
        asked = entry.get("asked", "").rstrip(".")
        chose = {
            "ask_evidence_agent": "Asked the evidence agent.",
            "ask_policyholder_assistant": f"Asked the policyholder assistant for: {asked}.",
            "order_evidence": f"Chose {asked[:1].lower()}{asked[1:]}.",
        }[action]
        return f"{chose} {entry['reason']}"
    if agent == "policyholder_assistant":
        return entry["came_back"]
    return "Gave no answer." if failed else _read(entry)


def _read(entry: dict) -> str:
    """The evidence agent's run: what it read and what it saw of the house."""
    findings = entry.get("findings")
    if not findings:
        return entry.get("outcome", "")  # there was nothing to read
    inputs = entry.get("inputs")
    read = []
    if inputs:
        aerials = sum(name.startswith("aerial_") for name in inputs["pictures"])
        read += [_count(aerials, "picture") + " from above"] if aerials else []
        others = len(inputs["pictures"]) - aerials
        read += [_count(others, "photo")] if others else []
        read += ["the statement"] if inputs["statement"] else []
        read += ["the estimate"] if inputs["estimate"] else []
        read += [_count(len(inputs["uploads"]), "uploaded file")] if inputs["uploads"] else []
    listed = " and ".join([", ".join(read[:-1]), read[-1]] if len(read) > 1 else read) or "what was sent"
    words = f"Read {listed} for the checklist. The house: {checklist.DWELLING[findings['dwelling']['damage']]}."
    if findings["nothing_looks_wrong"]["status"] == "unsure":
        words += " Something sent needs a person’s look."
    return words


def _count(number: int, thing: str) -> str:
    return f"{number} {thing}{'' if number == 1 else 's'}"
