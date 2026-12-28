"""The daily limit on model use (capability 11).

An Azure budget only warns, so the app stops its own agents. Every model call an agent makes is priced
(app/agents/cost.py) and added to the day's total, which the working store keeps: it survives a restart, and Reset
demo leaves it. A day is a UTC day, like the free plan's own daily limits. The app runs as one instance, so the
total held in memory is the total.
"""

import threading
from collections.abc import Callable
from contextvars import ContextVar
from datetime import datetime, timezone

# US dollars a day: about 20 runs of the whole demo, at most $3 over the six judging days (decisions.md).
DAILY_LIMIT_USD = 0.50
SETTING = "CLAIMSURGE_DAILY_MODEL_LIMIT_USD"  # sets another limit, such as 0 to see the app stopped
STOPPED = "Today’s limit on model use is reached, so the agents have stopped until midnight UTC."


class LimitReached(RuntimeError):
    def __init__(self):
        super().__init__(STOPPED)


class ModelUse:
    """One app's spending on the models, day by day. `store` is where it's kept (app/store/working_store.py)."""

    def __init__(self, store, now: Callable[[], datetime], limit_usd: float = DAILY_LIMIT_USD):
        self.store, self.now, self.limit_usd = store, now, limit_usd
        self._lock = threading.Lock()
        self._day, self._spent = None, 0.0

    def spent_today(self) -> float:
        with self._lock:
            return self._read_today()

    def reached(self) -> bool:
        return self.spent_today() >= self.limit_usd

    def add(self, cost_usd: float) -> None:
        with self._lock:
            self._spent = round(self._read_today() + cost_usd, 6)
            if self.store:
                self.store.save_model_use(self._day, self._spent)

    def _read_today(self) -> float:
        day = self.now().astimezone(timezone.utc).date().isoformat()
        if day != self._day:
            self._spent = self.store.model_use(day) if self.store else 0.0
            self._day = day
        return self._spent


# The app's ModelUse, for the model calls made while it serves a request, or in work a request started (asyncio
# copies it into each task). None, as in a script, means no limit.
current: ContextVar[ModelUse | None] = ContextVar("model_use", default=None)


def reached() -> bool:
    """True when the agents must stop."""
    use = current.get()
    return use is not None and use.reached()
