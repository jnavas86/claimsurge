"""Answers one question the adjuster asks about the claim she has open (capability 14), and has the agents get what she
asks for, within the coordinator's limits (app/claim_run.py). The answer is checked against what the assistant read and
did, and each question is logged on the claim with who asked, why and what it cost.

Nothing here reaches the claims system: the API passes in what it holds (app/api/assistant.py).
"""

import time
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import TYPE_CHECKING

from app import access, assistant_records, checklist, claim_run, deadline, model_use, policyholder
from app.agents.cost import total_usage, usage_log
from app.assistant_records import CHECKLIST, LOG
from app.checklist import POLICY, THREAD
from app.claim_file import claim_file
from app.store.working_store import WorkingStore
from app.work import Work

if TYPE_CHECKING:  # these load Agent Framework, which would slow the app's start
    from app.agents.adjuster_assistant import Reply
    from app.agents.team import Team

HISTORY = 3  # the earlier questions and answers the assistant is told, so that "ask her for that" makes sense
KEPT = 50  # the most questions and answers kept on a claim
CLOSED = "The policyholder reported no damage, so the case is closed."
# What it refuses: why the log says so, and what the access log says, when the attempt is logged there too.
REFUSED = {
    "refused_other_claim": ("It asked about another claim. The assistant reads only the open one.",
                            "Asked the assistant about another claim."),
    "refused_siu": ("It asked for the SIU’s notes, which a desk adjuster doesn’t see.",
                    "Asked the assistant for the SIU’s notes."),
    "declined_decision": ("Only the adjuster decides. The assistant can’t.", None),
}
UNBACKED = "I couldn’t tie that answer to this claim’s records, so I’m not showing it. Please ask again."
NOTHING_DONE = "Nothing was done. Please ask again, or check the claim history."


class NoAnswer(Exception):
    """The assistant gave no answer. It is logged, never guessed."""


class Stopped(Exception):
    """The day's limit on model use is reached (capability 11). The log says so."""


class Reset(Exception):
    """The demo was reset while the assistant was working."""


class _Requested(claim_run._Run):
    """One question, and the tools that answer it. What it asks the agents to get goes through the coordinator's own
    steps, limits and log, except the four specialist calls, which are the agents' own."""

    def __init__(self, case_id: str, store: WorkingStore, team: "Team", work: Work, adjuster: str, question: str,
                 view: Callable[[dict], dict]):
        super().__init__(case_id, store, team)
        self.work, self.adjuster, self.question, self.view = work, adjuster, question, view
        self.requested_by = adjuster
        self.why = f"{adjuster} asked: “{question}”"
        self.seen: set[str] = set()  # the sources its tools showed it
        self.actions: list[dict] = []  # what it asked for, and whether that was done
        self.why_not: str | None = None  # why something she asked for wasn't done, in words for her
        self.unsent = False  # a message was put on the case but can't reach the policyholder

    def case(self) -> dict:
        case = self.store.case(self.case_id)
        if case is None:
            raise Reset
        return case

    def coordinator_step(self, action: str, asked: str, reason: str, **details) -> None:
        """In place of the coordinator's: logs what the assistant chose or answered, with the time and cost of its
        model calls since the last step."""
        calls = list(self.calls)
        self.calls.clear()
        assistant = self.team.adjuster
        self.add({
            "agent": "adjuster_assistant", "decided_by": "agent", "action": action, "asked": asked, "reason": reason,
            "agent_version": assistant.version, "model": assistant.model,
            "seconds": round(sum(call["seconds"] for call in calls), 2),
            **usage_log(assistant.model, total_usage(calls)), **details,
        })

    def answer_step(self, kind: str | None, outcome: str) -> None:
        refused = REFUSED.get(kind)
        self.coordinator_step("refuse" if refused else "answer", self.question,
                              refused[0] if refused else f"{self.adjuster} asked.", outcome=outcome, kind=kind)

    # The assistant's tools: each reads the open claim, or asks the agents for evidence.

    def tools(self) -> dict[str, Callable]:
        reads = {name: self._reader(show) for name, show in assistant_records.READS.items()}
        return {**reads, "ask_policyholder": self.ask_policyholder, "read_evidence_again": self.read_evidence_again,
                "order_evidence": self.order}

    def _reader(self, show: Callable) -> Callable:
        async def read() -> str:
            case = self.case()
            lines = show(case, self.view(case))
            self.seen |= assistant_records.sources(lines)
            return assistant_records.text(lines)

        return read

    def _shown(self, source: str, result: str) -> str:
        self.seen.add(source)
        return f"[{source}] {result}"

    def _not_done(self, action: str, why: str) -> str:
        self.actions.append({"tool": action, "done": False})
        self.why_not = why
        return self._shown(LOG, self.refuse(action, why))

    async def _in_turn(self, action: Callable[[], Awaitable[str]]) -> str:
        result = await self.work.in_turn(self.case_id, action)
        if result is None:
            raise Reset
        return result

    async def ask_policyholder(self, what: str) -> str:
        case = self.case()
        if policyholder.status(case) == "closed":
            return self._not_done("ask_policyholder", CLOSED)
        if policyholder.waiting_for_reply(case):
            return self._not_done("ask_policyholder", _unanswered(case))
        before, statuses = len(case.get("messages", [])), _statuses(case)
        result = await self._in_turn(lambda: self.ask_policyholder_assistant(what, self.why))
        messages = self.case().get("messages", [])
        sent = next((n for n in range(before, len(messages)) if messages[n].get("asks_for")), None)
        self.actions.append({"tool": "ask_policyholder", "done": sent is not None, "message": sent,
                             "statuses": statuses})
        if sent is None:
            self.why_not = result.removeprefix("Not done. ")
            return self._shown(LOG, result)
        message = messages[sent]
        self.unsent = bool(message.get("not_sent"))
        reply = ("It isn’t really sent, because this policyholder has no phone view in this demo, so no reply will "
                 "come." if self.unsent else "A reply can take hours. In this demo they reply with photos, or by phone.")
        return self._shown(THREAD, f"Done. The message is on the case: “{message['paragraphs'][1]}” {reply}")

    def with_what_to_do_instead(self, shown: dict) -> dict:
        """When something she asked for wasn't done, or a message can't reach the policyholder, the reply ends with
        what she can do, in the app's own words. Words that only say nothing was done give way to why."""
        if not self.unsent and all(action["done"] for action in self.actions):
            return shown
        case = self.case()
        parts = shown["parts"]
        if self.why_not and parts and parts[0]["text"] in (NOTHING_DONE, UNBACKED):
            parts = [{"text": self.why_not, "source": LOG}]
        first, phone = case["policy"]["holder"].split()[0], case["policy"]["phone"]
        call = {"text": f"You can call {first} at {phone}, the number on the claim.", "source": POLICY}
        return {**shown, "parts": [*parts, call]}

    async def read_evidence_again(self) -> str:
        case = self.case()
        if policyholder.status(case) == "closed":
            return self._not_done("read_evidence_again", CLOSED)
        readings = _readings(case)
        result = await self._in_turn(self._read_again)
        read = _readings(self.case()) > readings
        self.actions.append({"tool": "read_evidence_again", "done": read})
        return self._shown(CHECKLIST if read else LOG, result)

    async def _read_again(self) -> str:
        readings = _readings(self.case())
        result = await self.ask_evidence_agent(self.why)
        if self.evidence_tries and _readings(self.case()) == readings and readings:
            # A failed second reading keeps what the first one showed.
            case = self.case()
            self.save_checklist(claim_run._checklist_now(case, claim_file(case)))
            self.rule("kept_checklist", "The evidence agent gave no answer, so the checklist stays as it was.")
            return "Not done. The evidence agent gave no answer, so the checklist stays as it was."
        return result

    async def order(self, kind: str, what: str) -> str:
        case = self.case()
        if policyholder.status(case) == "closed":
            return self._not_done("order_evidence", CLOSED)
        orders = len(case.get("evidence_orders", []))
        result = await self._in_turn(lambda: self.order_evidence(kind, what, self.why))
        ordered = len(self.case().get("evidence_orders", [])) > orders
        self.actions.append({"tool": "order_evidence", "done": ordered})
        return self._shown(LOG, result)


async def ask(case_id: str, store: WorkingStore, team: "Team", work: Work, who: dict, question: str,
              view: Callable[[dict], dict], now: datetime) -> dict:
    """Answers `question` from `who`, the adjuster, and returns what it adds to the claim's conversation. `view` gives
    the claim's payments and decisions from the claims system. Raises NoAnswer, Stopped or Reset."""
    from app.agents.adjuster_assistant import Reply, question_message  # on first use: loading Agent Framework is slow

    start = time.perf_counter()
    run = _Requested(case_id, store, team, work, who["name"], question, view)
    if run.stopped_at_limit():
        raise Stopped
    history = run.case().get("conversation", [])[-HISTORY:]
    reply, outcome, cut_short = None, "Answered", False
    try:
        message = question_message(case_id, who["name"], question, history)
        reply = Reply.model_validate_json(await team.adjuster.run(message, run.tools(), run.calls))
    except model_use.LimitReached:  # the limit came up part way: what it spent is logged, and why it stopped
        cut_short, outcome = True, "No answer: the day’s limit on model use was reached."
    except Exception as problem:  # a failed call or a wrongly formed answer: logged, never guessed
        outcome = f"No answer: {type(problem).__name__}: {problem}"[:600]
    run.case()  # raises Reset when the demo was reset meanwhile
    shown = None
    if reply:
        shown, outcome = checked(reply, run.seen, any(action["done"] for action in run.actions))
        shown = run.with_what_to_do_instead(shown)
    run.answer_step(shown and shown["kind"], outcome)
    if cut_short:
        run.stopped_at_limit()
        raise Stopped
    if shown is None:
        raise NoAnswer
    if (refused := REFUSED.get(shown["kind"])) and refused[1]:
        access.record(store, case_id, who, now, refused[1])

    turn = {"id": run.work_id, "at": now.isoformat(timespec="seconds"), "asked_by": who["name"], "question": question,
            **shown, "actions": run.actions, "seconds": round(time.perf_counter() - start, 2)}
    case = run.case()
    case["conversation"] = [*case.get("conversation", []), turn][-KEPT:]
    store.save_case(case)
    return turn


def checked(reply: "Reply", seen: set[str], done: bool) -> tuple[dict, str]:
    """The reply as it is shown, and what the log says of it. "done" needs something done, and a fact needs a source
    the assistant was shown."""
    if reply.kind == "done" and not done:
        return _instead(NOTHING_DONE), "Not shown: it said done, and nothing was done."
    cited = {part.source for part in reply.parts if part.source}
    if cited - seen or (reply.kind == "answered" and not cited):
        return _instead(UNBACKED), "Not shown: it gave a fact without a source it had read."
    return reply.model_dump(), "Answered"


def _instead(words: str) -> dict:
    return {"kind": "not_done", "parts": [{"text": words, "source": None}], "offer": None}


def conversation(case: dict) -> list[dict]:
    """The claim's questions and answers for the screen, each with what came back since for what it asked the
    policyholder."""
    return [
        {
            **{key: turn[key] for key in ("id", "at", "question", "kind", "parts", "offer")},
            "reports": [report for action in turn["actions"] if (report := _came_back(case, action))],
        }
        for turn in case.get("conversation", [])
    ]


def _came_back(case: dict, action: dict) -> dict | None:
    """What the policyholder sent since the assistant asked, and what the evidence agent's reading of it changed."""
    if action.get("message") is None:
        return None
    messages = case.get("messages", [])
    request = messages[action["message"]]
    reply = next((m for m in messages[action["message"] + 1:]
                  if m["from"] == "policyholder" and policyholder.answers(m, request)), None)
    if reply is None:
        return None
    name = case["policy"]["holder"].split()[0]
    labels = {photo["name"]: photo["label"] for photo in (case.get("answer") or {}).get("photos", [])}
    sent = [f"“{labels[photo]}”" for photo in reply.get("photos", []) if photo in labels]
    words = f"{name} sent {' and '.join(sent)}." if sent else f"{name} replied: {' '.join(reply['paragraphs'])}"
    parts = [{"text": words, "source": THREAD}]
    # The first reading that included what she sent.
    photos = set(reply.get("photos", []))
    reading = next((entry for entry in case.get("agent_log", [])
                    if entry.get("agent") == "evidence" and entry.get("findings")
                    and photos <= set(entry.get("inputs", {}).get("pictures", []))), None) if photos else None
    if reading:
        changed = [f"“{title}” is now {reading['statuses'][key]}"
                   for key, (title, _) in checklist.CONDITIONS.items()
                   if reading["statuses"][key] != action["statuses"].get(key)]
        now = f"{'; '.join(changed)}." if changed else "Nothing in the checklist changed."
        parts.append({"text": f"The evidence agent has read it. {now}", "source": CHECKLIST})
    return {"at": reply["at"], "parts": parts}


def _statuses(case: dict) -> dict[str, str]:
    return {c["id"]: c["status"] for c in (case.get("checklist") or {}).get("conditions", [])}


def _unanswered(case: dict) -> str:
    """Why no new message can go while one is unanswered, in the adjuster's words."""
    asked = policyholder.open_request(case) or case["messages"][0]
    first, sent = case["policy"]["holder"].split()[0], deadline.day(asked["at"])
    return (f"{first} hasn’t answered the message of {sent:%b} {sent.day} yet, so nothing more can be sent until "
            f"{first} does.")


def _readings(case: dict) -> int:
    """How many times the evidence agent has answered on this claim."""
    return sum(1 for entry in case.get("agent_log", []) if entry.get("agent") == "evidence" and entry.get("findings"))
