"""The rule behind capability 8: repair estimates from one contractor that match line by line, and the facts about each
home they're for. Ordinary code, no model. A match is not a finding: the fraud agent judges it (app/agents/fraud.py).

Its words describe the evidence only, never a suspicion about anyone.
"""

from app import sample_data
from app.claim_file import claim_documents

# Each line's quantity and unit price within this share of the other's. An assumption (decisions.md).
CLOSE = 0.05
_WORDS = ("", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten")


def estimate_of(case: dict) -> dict | None:
    """The repair estimate on a filed claim, or None."""
    estimate_id = claim_documents(case).get("estimate_id")
    return sample_data.estimate(estimate_id) if estimate_id else None


def match(one: dict, other: dict) -> bool:
    """True when two estimates are from one contractor, with the same lines, each with its quantity and unit price
    close to the other's."""
    lines, others = _lines(one), _lines(other)
    return (
        one["contractor"] == other["contractor"]
        and [code for code, _, _ in lines] == [code for code, _, _ in others]
        and all(_close(quantity, theirs) and _close(price, their_price)
                for (_, quantity, price), (_, theirs, their_price) in zip(lines, others))
    )


def matching(case: dict, cases: list[dict]) -> list[dict]:
    """The other filed claims whose estimate matches this claim's, in the order given."""
    estimate = estimate_of(case)
    if estimate is None:
        return []
    return [other for other in cases
            if other["case_id"] != case["case_id"] and (theirs := estimate_of(other)) and match(estimate, theirs)]


def shingled_sqft(estimate: dict) -> int | None:
    """The roof area the estimate charges shingles for. A square is 100 square feet."""
    squares = next((line["quantity"] for line in estimate["lines"] if line["code"] == "RF-SHNG"), None)
    return squares * 100 if squares else None


def facts(case: dict) -> dict:
    """What the fraud agent judges one claim by: the home's roof, what its estimate charges, and what the pictures
    show. Nothing a person wrote or uploaded."""
    estimate = estimate_of(case)
    reading = next((entry for entry in reversed(case.get("agent_log", []))
                    if entry.get("agent") == "evidence" and entry.get("findings")), None)
    findings = reading["findings"] if reading else None
    return {
        "roof_sqft": case["policy"]["roof_sqft"],
        "charged_sqft": shingled_sqft(estimate),
        "total": estimate["total"],
        "signed_date": estimate["signed_date"],
        "dwelling": findings and findings["dwelling"],
        "photos": findings["photos"] if findings else [],
    }


def evidence(cases: list[dict]) -> str:
    """The rule's finding in words, such as "Four estimates from one contractor match line by line, for roofs of
    different sizes." """
    count = len(cases)
    words = _WORDS[count] if count < len(_WORDS) else str(count)
    sizes = {case["policy"]["roof_sqft"] for case in cases}
    roofs = "roofs of different sizes" if len(sizes) > 1 else "roofs of the same size"
    return f"{words} estimates from one contractor match line by line, for {roofs}."


def _lines(estimate: dict) -> list[tuple]:
    return sorted((line["code"], line["quantity"], line["unit_price"]) for line in estimate["lines"])


def _close(one: float, other: float) -> bool:
    return abs(one - other) <= CLOSE * max(one, other)
