"""Starts the coordinator on a claim when something has arrived on it that the agents haven't read
(app/claim_run.py does the work).

Only these start it: a policyholder confirming damage or sending the requested photos from their phone view, and the
supervisor's demo control. No screen, timer or restart does. One run at a time on each claim, and different claims
run side by side. What the adjuster's assistant is asked to get (app/assistant_run.py) takes its turn on the claim too.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable

from app import claim_run
from app.store.working_store import WorkingStore

log = logging.getLogger(__name__)


class Work:
    """The runs under way in this app."""

    def __init__(self):
        self._locks: dict[str, asyncio.Lock] = {}
        self._runs: dict[asyncio.Task, str] = {}  # each run with its case

    def start(self, case_id: str, store: WorkingStore, team, started_by: str) -> asyncio.Task:
        """Works the claim in the background, after any run already on it. `started_by` goes in the log."""
        return self._track(case_id, self._run(case_id, store, team, started_by))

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
            case = store.case(case_id)
            if case is None or not claim_run.needs_work(case):
                return
            try:
                await claim_run.work_claim(case_id, store, team, started_by)
            except Exception:  # logged: the claim stays unchecked, so the demo control can try it again
                log.exception("Working %s failed.", case_id)
