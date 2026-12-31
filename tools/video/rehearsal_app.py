"""The app on this computer with stand-in agents and made-up data in memory, to rehearse the recording.

No model is called and nothing in Azure is read or written. Build the screens first (in web: npm ci, npm run build),
then, from the repository folder:
    .venv\\Scripts\\python.exe tools\\video\\rehearsal_app.py 8770
The stand-ins are the browser tests' own, slowed down so the claim history fills as it does with real agents.
"""

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402

from app import sample_data  # noqa: E402
from app.agents import team  # noqa: E402
from app.api.cases import agent_team  # noqa: E402
from app.main import create_app  # noqa: E402
from app.store import working_store  # noqa: E402
from tests.browser.test_assistant import Reading  # noqa: E402
from tests.browser.test_shell import ScriptedCoordinator  # noqa: E402
from tests.browser.test_siu_review import REASON  # noqa: E402
from tests.browser.test_tour import Explains, Words  # noqa: E402
from tests.fake_cosmos import fake_claims_system  # noqa: E402
from tests.fast.test_siu_review import Judge  # noqa: E402


def slowly(method, seconds):
    async def run(*args, **kwargs):
        await asyncio.sleep(seconds)
        return await method(*args, **kwargs)
    return run


claims, _ = fake_claims_system()
sample_data.load(claims)
app = create_app(True, claims=claims, store=working_store.in_memory())
coordinator, reading, words = ScriptedCoordinator(), Reading(), Words()
coordinator.run = slowly(coordinator.run, 2)
reading.read = slowly(reading.read, 4)
words.write = slowly(words.write, 3)
crew = team.Team(coordinator, reading, words, Explains(), fraud=Judge(reason=REASON))
app.dependency_overrides[agent_team] = lambda: crew
uvicorn.run(app, port=int(sys.argv[1]) if len(sys.argv) > 1 else 8770, log_level="warning")
