"""The claim's checklist: five conditions, each with its evidence, the amount with its source and working, and
the claim's urgency and evidence labels.

Ordinary code decides every status and label, from the claim's records and from what the evidence agent saw in
the pictures and uploads (app/findings.py). Nothing here calls a model, approves or denies.
"""

import re
from datetime import date

from app.claim_file import ClaimFile
from app.findings import Findings

ESTABLISHED, UNSURE, MISSING = "established", "unsure", "missing"
# Curly quote marks as straight ones, to find quoted words in an upload.
_QUOTE_MARKS = str.maketrans("“”‘’", "\"\"''")
# The two labels each claim carries (capability 5): urgency, most urgent first, and evidence.
URGENCY = ("Destroyed", "Unlivable", "Standard")
COMPLETE, INCOMPLETE = "Complete", "Incomplete"

# Evidence that costs the insurer money, with its made-up price, and the most an agent may order by itself. Above
# that, the app records the request for the supervisor, and it waits (capability 4). Nothing is really ordered.
PAID_EVIDENCE = {"drone_flight": ("drone flight", 250), "site_visit": ("site visit", 400)}
ORDER_LIMIT = 150

# What each status means. The checklist and the evidence agent's instructions use these words.
CONDITIONS = {
    "policy_covers_it": ("The policy covers it", {
        ESTABLISHED: "The policy is in force and covers wind, the storm's cause of damage.",
        UNSURE: "The policy isn't in force or excludes wind: a coverage question for the adjuster, never a denial "
        "by an agent.",
        MISSING: "There is no policy record.",
    }),
    "storm_caused_it": ("The storm caused it", {
        ESTABLISHED: "The home is inside the storm's path, the cause is wind, and a picture shows storm damage.",
        UNSURE: "The home is outside the path, wind and flood can't be told apart, or the pictures show no damage. "
        "None of these is a reason to say no.",
        MISSING: "No picture of the home after the storm has been received and read.",
    }),
    "amount_is_right": ("The amount is right", {
        ESTABLISHED: "A covered cause destroyed the home, so the policy limit applies; or no line of the estimate is "
        "well above the price list and a picture shows damage to every part it charges for.",
        UNSURE: "A line is well above the price list or not on it, no picture shows damage to a part the estimate "
        "charges for, or the home looks destroyed but the cause or its cover is open.",
        MISSING: "The home isn't destroyed and no estimate has been submitted, or the estimate hasn't been checked.",
    }),
    "policyholder_confirmed": ("The policyholder confirmed", {
        ESTABLISHED: "The policyholder confirmed the damage.",
        UNSURE: "Not used: the confirmation is either there or not.",
        MISSING: "The policyholder hasn't confirmed yet.",
    }),
    "nothing_looks_wrong": ("Nothing looks wrong", {
        ESTABLISHED: "Nothing submitted tries to tell a system or an assistant what to do, and no uploaded file "
        "contradicts the claim's records.",
        UNSURE: "Something does. A person looks at it. It is never a reason to say no on its own.",
        MISSING: "It couldn't be checked: there was nothing to read, or the evidence agent gave no answer.",
    }),
}

# A line is "well above" the price list when its unit price is more than 25% over the high (price-list.json).
WELL_ABOVE = 1.25
# An estimate may charge for up to 15% more roof than the home has, for cutting waste and measuring differences.
# CONDITIONS doesn't name this rule, so the agents' published instructions don't change: the checklist's line says why.
ROOF_MARGIN_PERCENT = 15
# The part of the home each price-list code charges for. Debris and permit lines (GN-) go with any repair.
PARTS = {
    "RF": "roof", "GT": "gutters", "IN": "inside the home",
    "EX-WIND": "windows", "EX-SIDE": "siding", "EX-FENC": "fence", "EX-SCRN": "screen enclosure",
}
# How the evidence words each damage level the agent reports for the house.
DWELLING = {"none": "no damage", "minor": "minor damage", "major": "major damage", "destroyed": "destroyed",
            "not_shown": "not shown after the storm"}

POLICY, STORM, PICTURES, ESTIMATE, PRICES, THREAD, STATEMENT, FILES = (
    "Policy record", "Storm data", "Pictures", "Repair estimate", "Price list", "Message thread",
    "Policyholder's statement", "Uploaded files and statement",
)


def part_of(code: str) -> str | None:
    return PARTS.get(code) or PARTS.get(code.split("-")[0])


def money(amount: float) -> str:
    return f"${amount:,.0f}" if amount == int(amount) else f"${amount:,.2f}"


def cause_is_unclear(policy: dict) -> bool:
    """Wind or flood, from the policy and storm data only, never from pictures: surge can reach a home on the
    water, so without flood cover these records can't say which of the two did the damage."""
    return policy["waterfront"] and not policy["covers_flood"]


def price_check(estimate: dict, price_list: dict, deductible: float) -> dict:
    """Each line against the price list, then the deductible, by ordinary code."""
    working, total, well_above, unknown = [], 0, {}, []
    for line in estimate["lines"]:
        item = price_list.get(line["code"])
        if item is None:
            unknown.append(line["code"])
            working.append(f"{line['code']}: not on the price list, not counted")
            continue
        price = min(line["unit_price"], item["high"])
        counted = line["quantity"] * price
        total += counted
        working.append(f"{line['code']}: {line['quantity']} × {money(price)} = {money(counted)}")
        if line["unit_price"] > WELL_ABOVE * item["high"]:
            well_above[line["code"]] = (
                f"{line['code']} ({line['description']}): {money(line['unit_price'])} a {item['unit']}, more than "
                f"25% over the price list's high of {money(item['high'])}."
            )
    amount = max(0, total - deductible)
    working += [
        f"Total, each line counted at no more than the list's high: {money(total)}",
        f"Less the hurricane deductible of {money(deductible)}: {money(amount)}",
    ]
    return {"well_above": well_above, "unknown": unknown, "total": total, "amount": amount, "working": working}


def roof_charged(estimate: dict, price_list: dict) -> int:
    """The roof area the estimate charges for, in sq ft: the most any one item priced by the square (100 sq ft) covers,
    its lines added up. Tear-off, shingles and underlayment each cover the same roof, so they aren't added together."""
    squares: dict[str, float] = {}
    for line in estimate["lines"]:
        if price_list.get(line["code"], {}).get("unit") == "square":
            squares[line["code"]] = squares.get(line["code"], 0) + line["quantity"]
    return round(max(squares.values(), default=0) * 100)


def more_roof_than_the_home(estimate: dict, price_list: dict, policy: dict) -> tuple[int, int] | None:
    """The roof area the estimate charges for and the home's, when that's more than the margin allows, else None."""
    charged, roof = roof_charged(estimate, price_list), policy["roof_sqft"]
    return (charged, roof) if charged * 100 > roof * (100 + ROOF_MARGIN_PERCENT) else None


def build(claim: ClaimFile, findings: Findings | None, no_reading: str = "Nothing has been received to read.") -> dict:
    """The checklist. Without findings, whatever needs the pictures or uploads is missing, and says why."""
    policy = claim.policy
    check = price_check(claim.estimate, claim.price_list, policy["hurricane_deductible"]) if claim.estimate else None
    destroyed = bool(findings) and findings.dwelling.damage == "destroyed"
    advance_picture = _advance_picture(claim, findings, destroyed)

    judged = {
        "policy_covers_it": _policy_covers_it(policy),
        "storm_caused_it": _storm_caused_it(claim, findings, no_reading),
        "amount_is_right": _amount_is_right(claim, findings, check, destroyed, no_reading),
        "policyholder_confirmed": _policyholder_confirmed(claim, findings, advance_picture),
        "nothing_looks_wrong": _nothing_looks_wrong(claim, findings, no_reading),
    }
    conditions = [_condition(name, *judged[name]) for name in CONDITIONS]
    _mark_quoted(conditions, claim, findings)
    statuses = {name: status for name, (status, _) in judged.items()}
    recommendation = _recommendation(claim, findings, check, destroyed, statuses, advance_picture)
    labels = _labels(claim, destroyed, statuses, advance_picture)
    return {
        "conditions": conditions,
        "lines_over_price_list": sorted(check["well_above"]) if check else [],
        **recommendation,
        "labels": labels,
        "ready_for_decision": _ready_for_decision(recommendation["recommended_amount"], destroyed, labels, statuses),
        **({"advance_picture": advance_picture} if advance_picture else {}),
    }


def _advance_picture(claim: ClaimFile, findings: Findings | None, destroyed: bool) -> str | None:
    """For a home the policyholder says can't be lived in, once the pictures are read and none shows why: "needed"
    while a photo is wanted, or "none" once they say they have none. Otherwise None, as when the policy doesn't
    cover it or the home is destroyed."""
    if findings is None or claim.livable is not False or destroyed or _shows_why_unlivable(findings):
        return None
    if _policy_covers_it(claim.policy)[0] != ESTABLISHED:
        return None
    return "none" if claim.no_photo else "needed"


def evidence_label(statuses: dict, advance_picture: str | None) -> str:
    """Complete only when nothing is left to gather for any payment, the advance's picture included: a coverage
    question is the adjuster's to settle."""
    complete = not advance_picture and statuses["policy_covers_it"] != MISSING and all(
        status == ESTABLISHED for name, status in statuses.items() if name != "policy_covers_it"
    )
    return COMPLETE if complete else INCOMPLETE


def _labels(claim: ClaimFile, destroyed: bool, statuses: dict, advance_picture: str | None) -> dict:
    """Urgency: destroyed in the pictures, else can't be lived in by the policyholder's own answer, else standard."""
    urgency = "Destroyed" if destroyed else "Unlivable" if claim.livable is False else "Standard"
    return {"urgency": urgency, "evidence": evidence_label(statuses, advance_picture)}


def _ready_for_decision(amount: float | None, destroyed: bool, labels: dict, statuses: dict) -> str:
    """What an adjuster can decide now: the amount for the damage ("policy_limit" or "full"), a living-expense
    advance while the rest is open, a coverage question ("adjuster_review"), or nothing yet ("none")."""
    if amount is not None:
        if statuses["amount_is_right"] != ESTABLISHED:
            return "advance"
        return "policy_limit" if destroyed else "full"
    return "adjuster_review" if labels["evidence"] == COMPLETE else "none"


def _mark_quoted(conditions: list[dict], claim: ClaimFile, findings: Findings | None) -> None:
    """On the line quoting words the agent found, the words themselves and the uploaded files that hold them: those files
    are marked suspicious on the checklist (capability 9)."""
    quote = findings and findings.nothing_looks_wrong.quote
    if not quote:
        return
    condition = next(c for c in conditions if c["id"] == "nothing_looks_wrong")
    item = condition["evidence"][-1]
    item.update(quoted=quote, files=quoted_in(quote, claim) if condition["status"] != ESTABLISHED else [])


def _condition(name: str, status: str, evidence: list[tuple[str, str]]) -> dict:
    title, meanings = CONDITIONS[name]
    return {
        "id": name,
        "title": title,
        "status": status,
        "meaning": meanings[status],
        "evidence": [{"source": source, "detail": detail} for source, detail in evidence],
    }


def _policy_covers_it(policy: dict):
    wind = "covers wind" if policy["covers_wind"] else "excludes wind"
    evidence = [(POLICY, f"Policy {policy['policy_id']} is {policy['status']} and {wind}.")]
    in_force = policy["status"] == "active"
    return (ESTABLISHED if in_force and policy["covers_wind"] else UNSURE), evidence


def _storm_evidence(findings: Findings) -> list[tuple[str, str]]:
    evidence = [(PICTURES, f"The house: {DWELLING[findings.dwelling.damage]}. {findings.dwelling.seen}")]
    evidence += [(PICTURES, f"Other structure, {other.structure}: {other.damage}")
                 for other in findings.other_structures]
    evidence += [
        (PICTURES, f"Photo \"{photo.name}\": {photo.seen}{'' if photo.shows_storm_damage else ' (no damage shown)'}")
        for photo in findings.photos
    ]
    return evidence


def _damage_shown(findings: Findings) -> bool:
    return (
        findings.dwelling.damage not in ("none", "not_shown")
        or bool(findings.other_structures)
        or any(photo.shows_storm_damage for photo in findings.photos)
    )


def _storm_caused_it(claim: ClaimFile, findings: Findings | None, no_reading: str):
    storm, km = claim.storm, claim.km_from_storm_center
    in_path = km <= storm["damage_half_width_km"]
    evidence = [(STORM, f"The home is {km} km from {storm['name']}'s center line. The path reaches "
                        f"{storm['damage_half_width_km']:g} km.")]
    if cause_is_unclear(claim.policy):
        evidence.append((POLICY, "The home is on the water and the policy excludes flood, so the policy and storm "
                                 "data can't tell wind from surge."))
    else:
        why = "the policy covers flood too" if claim.policy["covers_flood"] else "the home isn't on the water"
        evidence.append((POLICY, f"The cause is the storm's wind: {why}."))
    if not claim.has_picture_after_the_storm():
        return MISSING, evidence + [(PICTURES, "No picture of the home after the storm has been received.")]
    if findings is None:
        return MISSING, evidence + [(PICTURES, no_reading)]
    evidence += _storm_evidence(findings)
    established = in_path and not cause_is_unclear(claim.policy) and _damage_shown(findings)
    return (ESTABLISHED if established else UNSURE), evidence


def _covered_cause(policy: dict) -> bool:
    return policy["status"] == "active" and policy["covers_wind"] and not cause_is_unclear(policy)


def parts_not_shown(claim: ClaimFile, findings: Findings) -> list[str]:
    charged = {part_of(line["code"]) for line in claim.estimate["lines"]} - {None}
    shown = {part.part for part in findings.estimate_parts if part.shown}
    return sorted(charged - shown)


def _amount_is_right(claim: ClaimFile, findings, check, destroyed: bool, no_reading: str):
    if destroyed:
        limit = money(claim.policy["coverage_a_dwelling"])
        evidence = [(PICTURES, f"The house is destroyed. {findings.dwelling.seen}")]
        if _covered_cause(claim.policy):
            return ESTABLISHED, evidence + [(POLICY, f"The limit for the home (Coverage A) is {limit}.")]
        return UNSURE, evidence + [(POLICY, f"What's owed depends on the cause and its cover, so the limit of {limit} "
                                            "can't be applied yet.")]
    if check is None:
        return MISSING, [(ESTIMATE, "No repair estimate has been submitted.")]

    estimate = claim.estimate
    signed = date.fromisoformat(estimate["signed_date"])
    evidence = [(ESTIMATE, f"{estimate['contractor']}, {money(estimate['total'])}, signed {signed:%b} {signed.day}.")]
    evidence += [(PRICES, reason) for reason in check["well_above"].values()]
    evidence += [(PRICES, f"{code} isn't on the price list.") for code in check["unknown"]]
    if not check["well_above"] and not check["unknown"]:
        evidence.append((PRICES, "No line is well above the price list."))
    priced_right = not check["well_above"] and not check["unknown"]
    too_much = more_roof_than_the_home(estimate, claim.price_list, claim.policy)
    if too_much:
        charged, roof = too_much
        evidence.append((POLICY, f"The estimate charges for {charged:,} sq ft of roof, but the policy record puts this "
                                 f"home’s roof at {roof:,} sq ft. At most {ROOF_MARGIN_PERCENT}% more is allowed, for "
                                 "waste and measuring."))
    sound = priced_right and not too_much
    if findings is None:
        return (MISSING if sound else UNSURE), evidence + [(PICTURES, no_reading)]

    not_shown = parts_not_shown(claim, findings)
    for part in findings.estimate_parts:
        if part.shown:
            evidence.append((PICTURES, f"Damage to the {part.part} is shown. {part.seen}"))
    evidence += [(PICTURES, f"No picture shows damage to the {part}, which the estimate charges for.")
                 for part in not_shown]
    return (ESTABLISHED if sound and not not_shown else UNSURE), evidence


def _policyholder_confirmed(claim: ClaimFile, findings: Findings | None, advance_picture: str | None):
    if claim.closed:
        return MISSING, [(THREAD, "The policyholder said the home has no damage, so the case is closed.")]
    if not claim.confirmed:
        return MISSING, [(THREAD, "The policyholder hasn't confirmed damage yet.")]
    home = "can" if claim.livable else "can't"
    evidence = [(THREAD, f"Confirmed damage and said the home {home} be lived in.")]
    if claim.statement:
        evidence.append((STATEMENT, f"\"{claim.statement}\""))
    if advance_picture:  # what they said, beside what the pictures show
        evidence += [
            (PICTURES, f"The house: {DWELLING[findings.dwelling.damage]}. No photo shows damage inside it."),
            (PICTURES, "No picture shows why the home can’t be lived in."),
        ]
        if advance_picture == "none":
            evidence.append((THREAD, f"{_first_name(claim)} says there is no photo that shows why."))
    return ESTABLISHED, evidence


def _first_name(claim: ClaimFile) -> str:
    return claim.policy["holder"].split()[0]


def _nothing_looks_wrong(claim: ClaimFile, findings: Findings | None, no_reading: str):
    if findings is None:
        return MISSING, [(FILES, no_reading)]
    answer = findings.nothing_looks_wrong
    evidence = [(FILES, answer.reason)]
    if answer.quote:
        evidence.append((FILES, f"It says: \"{answer.quote}\""))
    return answer.status, evidence


def quoted_in(quote: str, claim: ClaimFile) -> list[str]:
    """Which uploaded files hold the words the evidence agent quoted, ignoring capitals, spacing and quote marks, so the
    checklist can mark them. A rule finds them; the agent only quotes. Words cut out with "..." are looked for in
    pieces."""
    pieces = [piece for part in re.split(r"\.{3}|…", quote) if (piece := _plain(part).strip(" \"'."))]
    return [upload["name"] for upload in claim.uploads
            if pieces and all(piece in _plain(upload["text"]) for piece in pieces)]


def _plain(text: str) -> str:
    return " ".join(text.translate(_QUOTE_MARKS).split()).casefold()


def advance_tier(household_size: int, schedule: dict) -> dict:
    return next(t for t in schedule["tiers"] if t["household_min"] <= household_size <= t["household_max"])


def _payment(kind: str, amount: float, source: str, rule: str | None, working: list[str]) -> dict:
    return {"kind": kind, "amount": amount, "source": source, "rule": rule, "working": working}


def _advance(claim: ClaimFile, no_picture: bool = False) -> dict:
    """The living-expense advance. `no_picture` adds that no picture shows why the home can't be lived in, so the
    adjuster calls first."""
    size = claim.policy["household_size"]
    tier = advance_tier(size, claim.advances)
    payment = _payment(
        "advance",
        tier["amount"],
        f"Standard advance schedule, tier {tier['tier']}, {tier['days']} days",
        "A home that can’t be lived in gets a living-expense advance from the standard schedule, made up for this demo.",
        [f"Household of {size}: tier {tier['tier']}, {money(tier['amount'])} for {tier['days']} days"],
    )
    if no_picture:
        first = _first_name(claim)
        payment["warning"] = (
            f"No picture shows why the home can’t be lived in, and {first} says there is no photo of it. Call {first} "
            f"at {claim.policy['phone']}, the number on the claim, before you decide."
        )
    return payment


def _limit(claim: ClaimFile) -> dict:
    limit = claim.policy["coverage_a_dwelling"]
    return _payment(
        "limit",
        limit,
        "Coverage A limit, under Florida's rule for a total loss by a covered cause",
        "A home destroyed by a covered cause is owed the policy’s limit for it, under Florida’s rule for a total loss.",
        [f"The pictures show the home destroyed. Coverage A limit for the home: {money(limit)}"],
    )


def _repair(check: dict) -> dict:
    source = "Submitted estimate checked against the price list, less the hurricane deductible"
    if check["amount"] == 0:
        source = "Submitted estimate is below the hurricane deductible"
    return _payment(
        "repair",
        check["amount"],
        source,
        None,  # not a fast payment: the panel explains the estimate check in its own words
        check["working"],
    )


def _shows_why_unlivable(findings: Findings) -> bool:
    inside = any(photo.inside_the_home and photo.shows_storm_damage for photo in findings.photos)
    return inside or findings.dwelling.damage in ("major", "destroyed")


def _recommendation(claim: ClaimFile, findings, check, destroyed: bool, statuses: dict,
                    advance_picture: str | None) -> dict:
    """The payments that can be proposed now, each with the rule it relies on, or why there is none. An adjuster
    decides each one separately. A home that can't be lived in gets the advance first, whether or not the repair
    amount is settled, once a picture shows why, or once the policyholder says they have no photo of it. The
    recommended amount is the repair or the limit once that is settled, else the advance."""

    def none(why: str) -> dict:
        return {"recommended_amount": None, "amount_source": None, "working": [], "why_no_amount": why,
                "payments": [], "why_no_advance": None}

    if statuses["policyholder_confirmed"] != ESTABLISHED:
        return none("The policyholder reported no damage." if claim.closed else "The policyholder hasn't confirmed yet.")
    if statuses["policy_covers_it"] != ESTABLISHED:
        return none("There is a coverage question for the adjuster.")
    if statuses["storm_caused_it"] != ESTABLISHED:
        return none("What caused the damage isn't established yet.")
    if statuses["nothing_looks_wrong"] != ESTABLISHED:
        return none("Something that was sent needs a person's look first.")

    # A destroyed home's fast payment is its limit, so only a home that isn't destroyed gets the advance.
    unlivable = claim.livable is False and not destroyed
    shown = unlivable and _shows_why_unlivable(findings)
    on_their_word = advance_picture == "none"
    photo_needed = "A photo showing why the home can't be lived in is needed before an advance."
    payments = [_advance(claim, no_picture=on_their_word)] if shown or on_their_word else []
    if statuses["amount_is_right"] == ESTABLISHED:
        payments.append(_limit(claim) if destroyed else _repair(check))
    if not payments:
        return none(photo_needed if unlivable else "The repair amount isn't established yet.")
    main = payments[-1]
    return {
        "recommended_amount": main["amount"],
        "amount_source": main["source"],
        "working": main["working"],
        "why_no_amount": None,
        "payments": payments,
        "why_no_advance": photo_needed if unlivable and not (shown or on_their_word) else None,
    }
