"""Which advances the adjuster can approve together (capability 6): a living-expense advance that follows the standard
schedule exactly, up to the limit in advance-schedule.json, and passes every check. Repairs and policy-limit payments
never enter a batch. Ordinary code, and only what to show: approving is the adjuster's (app/api/decisions.py).

A claim with an SIU review open (app/siu_review.py) fails its last check, so its advance is decided on its own.
"""

from app import hold, sample_data, storm
from app.checklist import advance_tier, cause_is_unclear, money


def checks(case: dict, amount: float) -> list[dict]:
    """Each check on a filed claim's advance of `amount`: whether it passed, and what it found."""
    policy, answer = case["policy"], case.get("answer") or {}
    schedule, reach = sample_data.advance_schedule(), storm.load()["damage_half_width_km"]
    size, km = policy["household_size"], case["km_from_storm_center"]
    tier = advance_tier(size, schedule)
    scheduled = f"the schedule gives {money(tier['amount'])} to a household of {size} (tier {tier['tier']})"
    cover = policy["coverage_d_living_expense"]

    if not policy["covers_wind"]:
        coverage = "wind is excluded"
    elif cause_is_unclear(policy):
        coverage = "wind and flood can't be told apart, and flood isn't covered"
    elif amount > cover:
        coverage = f"living expenses are covered up to {money(cover)} only"
    else:
        coverage = f"wind, with living expenses up to {money(cover)}"
    open_review = case["siu_review"] if hold.status(case) == hold.OPEN else None
    results = [
        ("The policy is active", policy["status"] == "active", f"{policy['policy_id']} is {policy['status']}"),
        ("The coverage applies", policy["covers_wind"] and not cause_is_unclear(policy) and amount <= cover, coverage),
        ("The home is in the storm’s path", km <= reach, f"{km} km from its center line; the path reaches {reach:g} km"),
        ("The policyholder confirmed", answer.get("damaged") is True,
         "confirmed the damage" if answer.get("damaged") else "hasn’t confirmed damage"),
        ("The amount follows the standard schedule",
         amount == tier["amount"] and amount <= schedule["batch_approval_limit"],
         scheduled if amount == tier["amount"] else f"{money(amount)}, but {scheduled}"),
        ("No SIU review is open", open_review is None,
         f"one is open, due {hold.day(open_review['due_at'])}" if open_review else "none is open"),
    ]
    if (case.get("checklist") or {}).get("advance_picture"):  # decided on its own, after a call
        results.append(("A picture shows why the home can’t be lived in", False, "none does"))
    return [{"title": title, "passed": passed, "detail": detail} for title, passed, detail in results]


def passed(case: dict, amount: float) -> list[str]:
    """The checks an advance of `amount` passes, as the claims system keeps them with its approval."""
    return [check["title"] for check in checks(case, amount) if check["passed"]]
