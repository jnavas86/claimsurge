"""Starts the coordinator on a claim when something has arrived on it that the agents haven't read
(app/claim_run.py does the work), and then compares its estimate with the other claims' (app/siu_review.py).

Only these start it: a policyholder confirming damage or sending the requested photos from their phone view, and the
supervisor's demo control. No screen, timer or restart does. One run at a time on each claim, and different claims
run side by side, but only one comparison at a time. Opening a claim prepared earlier starts the comparison alone. What
the adjuster's assistant is asked to get (app/assistant_run.py) takes its turn on the claim too.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone

from app import claim_run, siu_review
from app.store.working_store import WorkingStore

log = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Work:
    """The runs under way in this app. `now` is the app's clock, for a review's due date, and `approved_already` says
    whether a claim's repair is approved, which a review leaves alone."""

    def __init__(self, now: Callable[[], datetime] = _utc_now,
                 approved_already: Callable[[str], bool] | None = None):
        self.now, self.approved_already = now, approved_already
        self._locks: dict[str, asyncio.Lock] = {}
        self._runs: dict[asyncio.Task, str] = {}  # each run with its case
        self._comparing = asyncio.Lock()  # so two claims worked side by side can't open two reviews

    def start(self, case_id: str, store: WorkingStore, team, started_by: str) -> asyncio.Task:
        """Works the claim in the background, after any run already on it. `started_by` goes in the log."""
        return self._track(case_id, self._run(case_id, store, team, started_by))

    def compare(self, case_id: str, store: WorkingStore, team) -> asyncio.Task:
        """Compares the claim's estimate with the others' in the background, after any run already on it."""

        async def alone() -> None:
            async with self._locks.setdefault(case_id, asyncio.Lock()):
                await self._compare(case_id, store, team)

        return self._track(case_id, alone())

    async def in_turn(self, case_id: str, action: Callable[[], Awaitable[str]]) -> str | None:
        """Does something asked for on the claim, after any run already on it, and returns what it returns. It counts
        as working on the claim meanwhile. None when a reset stopped it."""

        async def locked() -> str:
            async with self._locks.setdefault(case_id, asyncio.Lock()):
                return await action()

        task = self._track(case_id, locked())
        await asyncio.wait([task])
        return None if task.cancelled() else task.result()

    def busy(self, case_id: str) -> bool:
        return case_id in list(self._runs.values())  # a copy: the phone view asks from another thread

    def working(self) -> set[str]:
        """The claims the agents are working on."""
        return set(list(self._runs.values()))

    async def stop(self) -> None:
        """Stops every run, so none writes after a reset."""
        runs = list(self._runs)
        for task in runs:
            task.cancel()
        await asyncio.gather(*runs, return_exceptions=True)

    def _track(self, case_id: str, run: Awaitable) -> asyncio.Task:
        task = asyncio.create_task(run)
        self._runs[task] = case_id
        task.add_done_callback(self._runs.pop)
        return task

    async def _run(self, case_id: str, store: WorkingStore, team, started_by: str) -> None:
        async with self._locks.setdefault(case_id, asyncio.Lock()):
            if store.case(case_id) is None:
                return
            # A run under way when the policyholder said they have no photo may have saved the checklist without it.
            claim_run.settle_no_photo(case_id, store)
            if not claim_run.needs_work(store.case(case_id)):
                return
            try:
                await claim_run.work_claim(case_id, store, team, started_by)
            except Exception:  # logged: the claim stays unchecked, so the demo control can try it again
                log.exception("Working %s failed.", case_id)
            await self._compare(case_id, store, team)

    async def _compare(self, case_id: str, store: WorkingStore, team) -> None:
        async with self._comparing:
            try:
                await siu_review.compare(case_id, store, team, self.now, self.approved_already)
            except Exception:  # logged: the claim goes on as it was
                log.exception("Comparing %s with other claims failed.", case_id)
