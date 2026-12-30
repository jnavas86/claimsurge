"""What the adjuster's decision view shows besides the case itself: the records behind its checklist (the ones
app/claim_file.py gives it), the photos the policyholder sent, and the agents' steps in plain words, with what they're
doing now. It only reads.
"""

from datetime import datetime

from app import checklist, photos, sample_data, storm
from app.claim_file import claim_documents, inputs_read

AGENTS = {"rules": "Rules", "coordinator": "Coordinator", "evidence": "Evidence agent",
          "policyholder_assistant": "Policyholder assistant", "adjuster_assistant": "Adjuster assistant",
          # The fraud agent (app/agents/fraud.py), named for what it does, so no claim carries a suspicion.
          "comparison": "Comparison agent"}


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
        "photos": photo_links(case),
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


def photo_links(case: dict, person: str = "adjuster") -> list[dict]:
    """The photos the policyholder sent, each with its address. Like the aerial pictures' (app/api/cases.py), it
    says who is looking, since an <img> can't send a header."""
    address = f"/api/cases/{case['case_id']}/photos"
    return [
        {
            **photo,
            "url": f"{address}/{photo['name']}?v={photos.version(case['policy_id'], photo['name'])}&as={person}",
        }
        for photo in (case.get("answer") or {}).get("photos", [])
    ]


def steps(case: dict) -> list[dict]:
    """The case's log as the agents' steps: who, what, why, whether a rule or an agent decided it, whether the adjuster
    asked for it, and how long into its run each one was. An assistant's answer also carries the question behind it."""
    shown, run, began = [], None, None
    for entry in case.get("agent_log", []):
        at = entry.get("at") or entry["started_at"]
        key = entry.get("work_id") or entry.get("run_id")
        if key != run:
            run, began = key, at
        what, why = _words(entry)
        shown.append({
            "who": AGENTS[entry["agent"]],
            # Only a log written before this was recorded lacks it: the demo control's own code ran the agent then.
            "decided_by": entry.get("decided_by", "rule"),
            "requested": bool(entry.get("requested_by")),
            "question": _question(entry),
            "what": what,
            "why": why,
            "run": run,
            "run_started": began,
            "after_s": int((datetime.fromisoformat(at) - datetime.fromisoformat(began)).total_seconds()),
            "seconds": entry.get("seconds", 0),
            "cost_usd": entry.get("cost_usd", 0),
        })
    return shown


def now_doing(case: dict) -> dict | None:
    """What the agents are doing on a claim they're working, told from the last step they logged. None when they've
    stopped and only have to finish."""
    # An answered question says nothing about what the agents are doing.
    log = [entry for entry in case.get("agent_log", [])
           if not (entry["agent"] == "adjuster_assistant" and entry.get("action") in ("answer", "refuse"))]
    last = (log[-1]["agent"], log[-1].get("action")) if log else None
    if last in (("coordinator", "stop"), ("rules", "stop"), ("rules", "wait_for_reply"), ("comparison", "no_review"),
                ("rules", "link_review"), ("rules", "link_request"), ("rules", "ask_estimate"),
                ("rules", "ask_why_unlivable"), ("rules", "no_photo")):
        return None
    if last == ("rules", "compare_estimates"):
        return {"who": AGENTS["comparison"], "what": "Comparing the estimate with other claims’ estimates…"}
    if last in (("rules", "hold_estimate"), ("rules", "join_review")):
        return {"who": AGENTS["policyholder_assistant"], "what": "Asking for a second estimate…"}
    if last in (("coordinator", "ask_evidence_agent"), ("rules", "read_arrivals"),
                ("adjuster_assistant", "ask_evidence_agent")):
        return {"who": AGENTS["evidence"], "what": f"Reading {_listed(inputs_read(case))}…"}
    if last in (("coordinator", "ask_policyholder_assistant"), ("adjuster_assistant", "ask_policyholder_assistant")):
        return {"who": AGENTS["policyholder_assistant"], "what": "Writing a message to the policyholder…"}
    return {"who": AGENTS["coordinator"], "what": "Choosing the next step…"}


def _words(entry: dict) -> tuple[str, str | None]:
    """A step in plain words: what was done, and the reason of whoever decided it."""
    agent, action = entry["agent"], entry.get("action")
    failed = _failed(entry)
    if agent == "rules":
        if action == "read_records":
            return "Filled the checklist from the claim’s records.", entry.get("started_by")
        if action == "mark_unsure":
            return "Marked what couldn’t be checked as unsure.", entry["reason"]
        if action == "refuse":
            return "Stopped a step.", entry["reason"]
        if action in ("hold_estimate", "join_review"):
            return entry["reason"], entry["evidence"]
        return entry["reason"], None  # one sentence says what the rule did and why
    if agent == "comparison":
        if failed:
            return "Gave no answer.", entry["reason"]
        if action == "no_review":
            return "Found an ordinary explanation for the matching estimates, so nothing is held.", entry["reason"]
        return "Asked for an SIU review of the estimate.", entry["reason"]
    if agent == "coordinator":
        if failed:
            return "Gave no answer, so it stopped.", None
        if action == "stop":  # its own words, unless it gave none
            return "Stopped.", None if entry["reason"] == entry["outcome"] else entry["reason"]
        return _chose(action, entry.get("asked", "")), entry["reason"]
    if agent == "adjuster_assistant":
        if action in ("answer", "refuse"):
            return f"{_said(entry)}{' to' if failed else ''}: “{entry['asked']}”", entry["reason"]
        return _chose(action, entry.get("asked", "")), entry["reason"]
    if agent == "policyholder_assistant":
        return entry["came_back"], None
    return ("Gave no answer." if failed else _read(entry)), None


def _failed(entry: dict) -> bool:
    return str(entry.get("outcome", "")).startswith("No answer")


def _said(entry: dict) -> str:
    """What the assistant did with a question."""
    return "Gave no answer" if _failed(entry) else "Refused" if entry["action"] == "refuse" else "Answered"


def _question(entry: dict) -> dict | None:
    """The adjuster's question behind one of the assistant's answers, and in a word or two what it did with it."""
    if entry["agent"] != "adjuster_assistant" or entry.get("action") not in ("answer", "refuse"):
        return None
    return {"by": entry.get("requested_by"), "text": entry["asked"], "reply": f"{_said(entry)}."}


def _chose(action: str, asked: str) -> str:
    """What the coordinator or the adjuster assistant chose to get."""
    asked = asked.rstrip(".")
    return {
        "ask_evidence_agent": "Asked the evidence agent.",
        "ask_policyholder_assistant": f"Asked the policyholder assistant for: {asked}.",
        "order_evidence": f"Chose {asked[:1].lower()}{asked[1:]}.",
    }[action]


def _read(entry: dict) -> str:
    """The evidence agent's run: what it read and what it saw of the house."""
    findings = entry.get("findings")
    if not findings:
        return entry.get("outcome", "")  # there was nothing to read
    words = (f"Read {_listed(entry.get('inputs'))} for the checklist. "
             f"The house: {checklist.DWELLING[findings['dwelling']['damage']]}.")
    if findings["nothing_looks_wrong"]["status"] == "unsure":
        words += " Something sent needs a person’s look."
    return words


def _listed(inputs: dict | None) -> str:
    """What the evidence agent reads, such as "2 pictures from above, 1 photo and the estimate"."""
    read = []
    if inputs:
        aerials = sum(name.startswith("aerial_") for name in inputs["pictures"])
        read += [_count(aerials, "picture") + " from above"] if aerials else []
        others = len(inputs["pictures"]) - aerials
        read += [_count(others, "photo")] if others else []
        read += ["the statement"] if inputs["statement"] else []
        read += ["the estimate"] if inputs["estimate"] else []
        read += [_count(len(inputs["uploads"]), "uploaded file")] if inputs["uploads"] else []
    return " and ".join([", ".join(read[:-1]), read[-1]] if len(read) > 1 else read) or "what was sent"


def _count(number: int, thing: str) -> str:
    return f"{number} {thing}{'' if number == 1 else 's'}"
