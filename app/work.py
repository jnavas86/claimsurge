"""Starts the coordinator on a claim when something has arrived on it that the agents haven't read
(app/claim_run.py does the work).

Only these start it: a policyholder confirming damage or sending the requested photos from their phone view, and the
supervisor's demo control. No screen, timer or restart does. One run at a time on each claim, and different claims
run side by side.
"""

import asyncio
import logging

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
        task = asyncio.create_task(self._run(case_id, store, team, started_by))
        self._runs[task] = case_id
        task.add_done_callback(self._runs.pop)
        return task

    def busy(self, case_id: str) -> bool:
        return case_id in list(self._runs.values())  # a copy: the phone view asks from another thread

    async def stop(self) -> None:
        """Stops every run, so none writes after a reset."""
        runs = list(self._runs)
        for task in runs:
            task.cancel()
        await asyncio.gather(*runs, return_exceptions=True)

    async def _run(self, case_id: str, store: WorkingStore, team, started_by: str) -> None:
        async with self._locks.setdefault(case_id, asyncio.Lock()):
            case = store.case(case_id)
            if case is None or not claim_run.needs_work(case):
                return
            try:
                await claim_run.work_claim(case_id, store, team, started_by)
            except Exception:  # logged: the claim stays unchecked, so the demo control can try it again
                log.exception("Working %s failed.", case_id)
