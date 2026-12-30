"""The guided tour's steps (docs/design/tour-script.md): which are done, from what the app has recorded, which role can
do what's next, and what to do first when a step can't be done yet.

A step is done only when the app has its result, never because the viewer moved on. Nothing records a batch approval
or a visit to the results, so those two are noted here. Everything else is read. Nothing here decides anything.
"""

import logging
import re
from datetime import datetime

from app import cases, claim_queue, decisions, demo_answers, hold, photos, prepared, sample_data, storm
from app.connector import APPROVED, ClaimsSystem
from app.store.working_store import WorkingStore

log = logging.getLogger(__name__)

# The sample claims the script's story follows.
MARISOL, LUCIA, NORA, DIEGO = "CS-2026-00417", "CS-2026-00440", "CS-2026-00444", "CS-2026-00446"
ABARA = "CS-2026-00448"  # prepared earlier with an advance, for steps 3 and 4 when the agents have stopped
NAMES = {DIEGO: "Diego Duvall", ABARA: "Caleb Abara"}
ADJUSTER, SUPERVISOR, SIU = "adjuster", "supervisor", "siu"
ASKING_TO_DECIDE = re.compile(r"\b(approve|deny|pay)\b", re.IGNORECASE)

# What to do first, as approved with the script (decisions.md).
LOAD = "First, load the storm (step 1)."
FILE_MARISOL = "First, file Marisol Vega’s claim (step 2)."
OPEN_MARISOL = "First, open Marisol Vega’s claim (step 3)."
FILE_LUCIA = "First, file Lucia Ibarra’s claim (step 5)."
FINISH_LUCIA = "First, let the agents finish her claim (step 6)."
PLAY = "First, play the sample answers (step 9)."
WORKING = "The agents are working. This takes a few seconds."
NO_DAMAGE = "She reported no damage, so no claim was filed. Reset the demo to follow the story."
CAN_STAY = "She said she can still live there, so no advance is proposed. Reset the demo to follow the story."
CANT_STAY = "She said she can’t live there; the story expects she can. Reset the demo to follow it."
UNCHECKED = "Her claim couldn’t be checked. As the supervisor, check it with the demo control."
DIDNT_ASK = "The coordinator didn’t ask her for photos this time. As the desk adjuster, press Ask Lucia for a photo."
SENT_BACK = "You sent it back, so nothing is paid. Reset the demo to follow the story."
NO_BATCH = "No advance is waiting to be approved together."
NO_REVIEW = "No review is open yet. It opens once the matching claims are checked."
STOPPED = "This needs the agents, which have stopped until midnight UTC."
NOT_CONNECTED = "The agents aren’t connected here."
USE_PREPARED = "Use {}’s claim, under Claims prepared earlier."

# What the screen rings, as "point": the step's own target ("step"), unless something else has to happen first. Where
# that has a place on the screen, it's ringed instead, and where it has none, nothing is.
INSTEAD = {UNCHECKED: "demo-control", DIDNT_ASK: "ask",
           **{USE_PREPARED.format(name): f"prepared:{name}" for name in NAMES.values()}}
NOTHING_TO_RING = {LOAD, FILE_MARISOL, OPEN_MARISOL, FILE_LUCIA, FINISH_LUCIA, PLAY, NO_DAMAGE, CAN_STAY, CANT_STAY,
                   SENT_BACK, NO_BATCH, NO_REVIEW, STOPPED, NOT_CONNECTED}


def note(store: WorkingStore, what: str, at: datetime) -> None:
    """Keeps that a batch was approved ("batch") or the results were read ("results"), until the demo is reset. A
    problem here is logged, and never fails or undoes what was done."""
    try:
        store.save_result({"id": f"tour-{what}", "case_id": "tour", "type": "tour", "what": what,
                           "at": at.isoformat(timespec="seconds")})
    except Exception:
        log.exception("Couldn't note the %s for the guided tour.", what)


def status(claims: ClaimsSystem, store: WorkingStore, *, agents: str, working: set[str]) -> dict:
    """Each step's state. `agents` is "ready", "stopped" at the day's limit on model use, or "off" when they aren't
    connected. `working` holds the claims they're working on now."""
    tour = _Tour(claims, store, agents, working)
    steps = [getattr(tour, f"step_{number}")() for number in range(1, 15)]
    return {"working": bool(working), "agents": agents, "unassigned": tour.unassigned(), "steps": steps}


def _step(done: bool, hint: str | None = None, *roles: str) -> dict:
    hint = None if done else hint
    point = None if hint in NOTHING_TO_RING else INSTEAD.get(hint, "step")
    return {"done": done, "roles": list(roles), "hint": hint, "point": point}


class _Tour:
    def __init__(self, claims: ClaimsSystem, store: WorkingStore, agents: str, working: set[str]):
        self.agents, self.working = agents, working
        self.cases = {case["case_id"]: case for case in store.cases()}
        self.records = {claim["claim_id"]: claim for claim in claims.claims()}
        self.log = store.access_log()
        self.reviews = store.reviews()
        self.notes = {item["what"] for item in store.results() if item["type"] == "tour"}
        self.loaded = len(self.cases) >= len(cases.homes_in_path(claims, storm.load()))

    # The facts the steps are worked out from.

    def opened(self, role: str, case_id: str, since: str = "") -> bool:
        """True when someone in `role` has opened the claim at or after `since`, as the access log has it."""
        return any(entry["outcome"] == "opened" and entry["role"] == role and entry["case_id"] == case_id
                   and entry["at"] >= since for entry in self.log)

    def checked(self, case_id: str) -> bool:
        case = self.cases.get(case_id)
        return bool(case) and claim_queue.checked(case)

    def reads(self, case_id: str) -> list[dict]:
        """The evidence agent's answers on the claim, oldest first."""
        return [entry for entry in self.cases.get(case_id, {}).get("agent_log", [])
                if entry.get("agent") == "evidence" and not entry["outcome"].startswith("No answer")]

    def proposes(self, case_id: str, kind: str) -> bool:
        return self.checked(case_id) and any(p["kind"] == kind for p in decisions.proposed(self.cases[case_id]))

    def approved(self, case_id: str, kind: str) -> bool:
        return any(d["kind"] == kind and d["outcome"] == APPROVED
                   for d in self.records.get(case_id, {}).get("decisions", []))

    def not_checked(self, case_id: str, first: str) -> str | None:
        """What stands between a story claim and its checklist, or None when it has one."""
        answer = self.cases.get(case_id, {}).get("answer")
        if not answer:
            return first
        if not answer["damaged"]:
            return NO_DAMAGE
        if case_id in self.working:
            return WORKING
        if not self.checked(case_id):
            return self.without_agents() or UNCHECKED
        return None

    def without_agents(self) -> str | None:
        return {"stopped": STOPPED, "off": NOT_CONNECTED}.get(self.agents)

    def use_prepared(self, case_id: str) -> str | None:
        """While the agents can't work, the claim prepared earlier to use instead, until its work is on the claim."""
        case = self.cases.get(case_id)
        if self.agents == "ready" or not case or not prepared.can_open(case, self.records.get(case_id)):
            return None
        return USE_PREPARED.format(NAMES[case_id])

    def instead_of_marisol(self) -> str | None:
        """While the agents can't check Marisol's claim, the prepared claim with an advance to use instead."""
        return None if self.checked(MARISOL) else self.use_prepared(ABARA)

    def following_marisol(self, step: dict) -> dict:
        """The step, ringing Caleb Abara's claim instead once his prepared one stands in for Marisol's."""
        stands_in = (self.agents != "ready" and not self.checked(MARISOL)
                     and bool(self.cases.get(ABARA, {}).get("prepared_earlier")))
        return {**step, "point": "stand-in"} if stands_in and step["point"] == "step" else step

    def unassigned(self) -> str | None:
        """A claim that isn't the desk adjuster's, for step 11."""
        theirs = sample_data.claim_numbers().values()
        return next((case_id for case_id in sorted(self.cases) if case_id not in theirs), None)

    def all_answered(self) -> bool:
        """True once every sample answer is in and every claim the agents could check is checked."""
        return self.loaded and not any(demo_answers.to_play(c) or demo_answers.to_check(c) for c in self.cases.values())

    # The script's steps.

    def step_1(self) -> dict:
        return _step(self.loaded, None, SUPERVISOR)

    def filed(self, case_id: str, livable: bool, first: str) -> tuple[bool, str | None]:
        """Whether the policyholder filed the claim as the script says, and if not, why the story can't go on."""
        if not self.loaded:
            return False, LOAD
        answer = self.cases[case_id].get("answer")
        if not answer:
            return False, first
        if not answer["damaged"]:
            return False, NO_DAMAGE
        if answer["livable"] != livable:
            return False, CAN_STAY if answer["livable"] else CANT_STAY
        return True, None

    def step_2(self) -> dict:
        done, hint = self.filed(MARISOL, False, None)
        return _step(done, hint, "policyholder")

    def step_3(self) -> dict:
        since = next((entry.get("at") or entry["started_at"] for entry in self.reads(MARISOL)), "")
        done = self.approved(MARISOL, "advance") or (
            self.proposes(MARISOL, "advance") and self.opened("desk adjuster", MARISOL, since))
        if not done and self.agents != "ready":
            done = bool(self.cases.get(ABARA, {}).get("prepared_earlier")) and self.opened("desk adjuster", ABARA)
        hint, role = None, ADJUSTER
        if not done:
            hint = self.instead_of_marisol() or (
                LOAD if not self.loaded else self.not_checked(MARISOL, FILE_MARISOL))
            if hint == UNCHECKED:
                role = SUPERVISOR
            elif hint is None and not self.proposes(MARISOL, "advance"):
                case = self.cases[MARISOL]
                hint = CAN_STAY if case["answer"]["livable"] else case["checklist"].get("why_no_advance")
        return self.following_marisol(_step(done, hint, role))

    def step_4(self) -> dict:
        done = self.approved(MARISOL, "advance") or (self.agents != "ready" and self.approved(ABARA, "advance"))
        hint = None
        if not done:
            record = self.records.get(MARISOL, {})
            if any(d["kind"] == "advance" and d["outcome"] == decisions.SENT_BACK for d in record.get("decisions", [])):
                hint = SENT_BACK
            elif not self.step_3()["done"]:
                hint = self.instead_of_marisol() or (OPEN_MARISOL if self.loaded else LOAD)
        return self.following_marisol(_step(done, hint, ADJUSTER))

    def step_5(self) -> dict:
        done, hint = self.filed(LUCIA, True, None)
        return _step(done, hint, "policyholder-lucia")

    def asked_at(self) -> str:
        """When Lucia was first asked for something, or "" when she wasn't."""
        messages = self.cases.get(LUCIA, {}).get("messages", [])
        return next((message["at"] for message in messages if message.get("asks_for")), "")

    def step_6(self) -> dict:
        since = max(self.asked_at(), next((e.get("at") or e["started_at"] for e in self.reads(LUCIA)), ""))
        done = self.checked(LUCIA) and LUCIA not in self.working and self.opened("desk adjuster", LUCIA, since)
        hint = None
        if not done:
            hint = LOAD if not self.loaded else self.not_checked(LUCIA, FILE_LUCIA)
        return _step(done, hint, SUPERVISOR if hint == UNCHECKED else ADJUSTER)

    def step_7(self) -> dict:
        case = self.cases.get(LUCIA, {})
        windows = {p["name"] for p in photos.all_photos(case["policy_id"])} - {
            p["name"] for p in photos.sample_photos(case["policy_id"])} if case else set()
        sent = bool(windows) and windows <= {p["name"] for p in (case.get("answer") or {}).get("photos", [])}
        read = next((e.get("at") or e["started_at"] for e in self.reads(LUCIA)
                     if windows <= set(e.get("inputs", {}).get("pictures", []))), None) if sent else None
        done = bool(read) and LUCIA not in self.working and self.proposes(LUCIA, "repair") and self.opened(
            "desk adjuster", LUCIA, read)
        hint, role = None, ADJUSTER if sent else "policyholder-lucia"
        if not done:
            hint = LOAD if not self.loaded else self.not_checked(LUCIA, FILE_LUCIA)
            if hint == UNCHECKED:
                hint, role = FINISH_LUCIA, ADJUSTER
            elif hint is None and not sent and not self.asked_at():
                hint, role = self.without_agents() or DIDNT_ASK, ADJUSTER
            elif hint is None and sent and not read:  # the photos arrived, and no run has read them
                hint, role = self.without_agents() or UNCHECKED, SUPERVISOR
            elif hint is None and sent:
                hint = case["checklist"].get("why_no_amount")
        return _step(done, hint, role)

    def step_8(self) -> dict:
        turns = [turn for case in self.cases.values() for turn in case.get("conversation", [])]
        explained = any(t["question"] == "Why this amount?" and t["kind"] == "answered" for t in turns)
        refused = any(t["kind"] == "declined_decision" or (ASKING_TO_DECIDE.search(t["question"]) and t["kind"] != "done")
                      for t in turns)
        hint = None
        if not (explained and refused):
            hint = self.without_agents()
            if not hint and not (self.checked(MARISOL) or self.checked(LUCIA)):
                hint = FINISH_LUCIA
        return _step(explained and refused, hint, ADJUSTER)

    def step_9(self) -> dict:
        done = self.all_answered()
        hint = None
        if not done:
            hint = LOAD if not self.loaded else WORKING if self.working else self.without_agents()
        return _step(done, hint, ADJUSTER if done else SUPERVISOR)

    def step_10(self) -> dict:
        done = "batch" in self.notes
        hint = None
        mine = sample_data.claim_numbers().values()
        offered = any(
            line["advance"] and all(check["passed"] for check in line["advance"]["checks"])
            for case_id, case in self.cases.items() if case_id in mine
            for line in [claim_queue.line(case, self.records.get(case_id))])
        if not done and not offered:
            if self.agents == "ready":
                hint = NO_BATCH if self.all_answered() else PLAY
            else:
                hint = self.use_prepared(ABARA) or NO_BATCH
        return _step(done, hint, ADJUSTER)

    def step_11(self) -> dict:
        theirs = sample_data.claim_numbers().values()
        done = any(entry["outcome"] == "refused" and entry["role"] == "desk adjuster" and entry["case_id"] not in theirs
                   for entry in self.log)
        return _step(done, None if self.loaded else LOAD, ADJUSTER)

    def step_12(self) -> dict:
        review = next((r for r in self.reviews if DIEGO in r["matched"]), None)
        seen = review is not None and self.opened("desk adjuster", DIEGO, review["opened_at"])
        investigated = review is not None and any(
            self.opened("SIU investigator", case_id, review["opened_at"]) for case_id in review["matched"])
        hint = None
        if review is None:
            # At the day's limit, only claims prepared earlier are filed, and the match needs two of them.
            hint = self.use_prepared(DIEGO) or self.use_prepared(ABARA)
            if not hint and not self.loaded:
                hint = LOAD
            elif not hint and self.agents == "ready" and not self.all_answered():
                hint = PLAY
            elif not hint:
                hint = NO_REVIEW if self.agents == "ready" or self.checked(DIEGO) else self.without_agents()
        step = _step(seen and investigated, hint, SIU if seen else ADJUSTER)
        # With the agents stopped, only the two prepared claims may be on the review, and the script's words about
        # four need its "At the daily limit" line.
        two = review is not None and set(review["matched"]) == {DIEGO, ABARA}
        return {**step, "limit_note": two and self.agents == "stopped"}

    def step_13(self) -> dict:
        case = self.cases.get(NORA, {})
        marked = any(e.get("files") for c in (case.get("checklist") or {}).get("conditions", []) for e in c["evidence"])
        since = next((e.get("at") or e["started_at"] for e in self.reads(NORA)), "")
        done = self.checked(NORA) and marked and self.opened("desk adjuster", NORA, since)
        hint = None
        if not done:
            hint = LOAD if not self.loaded else self.not_checked(NORA, self.without_agents() or PLAY)
        return _step(done, hint, ADJUSTER)

    def step_14(self) -> dict:
        return _step("results" in self.notes, None, ADJUSTER, SUPERVISOR)
