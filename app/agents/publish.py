"""Publishes an agent's definition to Foundry from the code, and finds the published version that matches it.

The app uses only a version that matches its own code exactly, so a change made in the portal, or published
from another copy of the code, doesn't reach it (decisions.md). Every agent connected here keeps to the daily limit
on model use (app/model_use.py).
"""

import time

from agent_framework import chat_middleware
from agent_framework.foundry import FoundryAgent
from azure.ai.projects import AIProjectClient
from azure.core.exceptions import HttpResponseError, ResourceNotFoundError

from app import model_use
from app.agents.cost import cost_usd

PERMISSION_WAITS = 24  # of 30 seconds each: 12 minutes


def keep_to_the_limit(model: str):
    """Around each of an agent's model calls: none starts once the day's limit is reached, and each is counted."""

    @chat_middleware
    async def limit(context, call_next):
        use = model_use.current.get()
        if use is None:
            return await call_next()
        if use.reached():
            raise model_use.LimitReached()

        def count(response):
            use.add(cost_usd(model, response.usage_details or {}))
            return response

        if context.stream:  # a streamed reply's tokens are known only at its end
            context.stream_result_hooks.append(count)
            return await call_next()
        await call_next()
        count(context.result)

    return limit


def published_version(project, name: str, wanted) -> str | None:
    """The newest version of the agent whose definition is exactly `wanted`, or None."""
    target = wanted.as_dict()
    try:
        for version in project.agents.list_versions(name, order="desc"):
            if version.definition.as_dict() == target:
                return version.version
    except ResourceNotFoundError:  # the agent doesn't exist yet
        return None
    return None


def connect(project_endpoint: str, name: str, wanted, credential, **options) -> tuple[str, FoundryAgent]:
    """The version of the agent that matches `wanted`, ready to run. Raises when Foundry has none."""
    project = AIProjectClient(endpoint=project_endpoint, credential=credential)
    version = published_version(project, name, wanted)
    if version is None:
        raise RuntimeError(f"Foundry has no {name} matching this code. Run: azd hooks run predeploy")
    agent = FoundryAgent(
        project_endpoint=project_endpoint,
        agent_name=name,
        agent_version=version,
        credential=credential,
        default_options={"store": False},  # the claim isn't kept on the service after the answer
        middleware=[keep_to_the_limit(wanted.model)],
        timeout=120,
        **options,
    )
    return version, agent


def publish(project, name: str, wanted) -> tuple[str, bool]:
    """The version matching `wanted`, creating it if there is none. True when it was created."""
    version = published_version(project, name, wanted)
    if version:
        return version, False
    return project.agents.create_version(agent_name=name, definition=wanted).version, True


def when_permitted(call, sleep=time.sleep):
    """Calls `call`, waiting while Foundry refuses it for lack of permission. Right after a first setup, the
    permission it just gave can take up to 10 minutes to arrive:
    https://learn.microsoft.com/azure/role-based-access-control/troubleshooting#azure-role-assignments
    """
    for _ in range(PERMISSION_WAITS):
        try:
            return call()
        except HttpResponseError as error:
            if error.status_code not in (401, 403):
                raise
        print("Waiting for permission to use Foundry to arrive. After a first setup this can take 10 minutes.",
              flush=True)
        sleep(30)
    return call()
