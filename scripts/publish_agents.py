"""Publishes the agents to Foundry from the code. azd runs it before each deployment (azure.yaml), and you can
run it alone with `azd hooks run predeploy`. A version that already matches the code is left as it is.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from azure.ai.projects import AIProjectClient  # noqa: E402

from app.agents import publish  # noqa: E402
from app.agents.team import AGENTS  # noqa: E402
from app.settings import azure_credential  # noqa: E402


def azd_env() -> dict[str, str]:
    """The environment, with azd's saved values added when azd didn't run this script."""
    if os.environ.get("FOUNDRY_PROJECT_ENDPOINT"):
        return dict(os.environ)
    command = ["azd", "env", "get-values", "--output", "json"]
    return {**os.environ, **json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout)}


env = azd_env()
project = AIProjectClient(endpoint=env["FOUNDRY_PROJECT_ENDPOINT"], credential=azure_credential(env))
for agent in AGENTS:
    version, created = publish.when_permitted(
        lambda: publish.publish(project, agent.NAME, agent.definition(env["FOUNDRY_MODEL"])))
    print(f"{agent.NAME}: version {version} {'published' if created else 'already matches the code'}")
