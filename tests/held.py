"""Holds made-up agents in the middle of each model call, so a check can look at what the screen shows mid-run."""

import asyncio
import threading


class Gate:
    def __init__(self):
        self.waiting, self.go = threading.Semaphore(0), threading.Semaphore(0)

    async def hold(self):
        self.waiting.release()
        while not self.go.acquire(blocking=False):
            await asyncio.sleep(0.01)

    def reached(self):
        """Waits until an agent is held."""
        assert self.waiting.acquire(timeout=10), "the agents didn't get this far"

    def release(self):
        self.go.release()


def held(gate, agent, method):
    """The made-up `agent`, holding at the gate each time `method` is called."""
    call = getattr(agent, method)

    async def held_call(*arguments):
        await gate.hold()
        return await call(*arguments)

    setattr(agent, method, held_call)
    return agent
