"""Publishes an agent's definition to Foundry from the code, and finds the published version that matches it.

The app uses only a version that matches its own code exactly, so a change made in the portal, or published
from another copy of the code, doesn't reach it (decisions.md).
"""

from agent_framework.foundry import FoundryAgent
from azure.ai.projects import AIProjectClient
from azure.core.exceptions import ResourceNotFoundError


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
