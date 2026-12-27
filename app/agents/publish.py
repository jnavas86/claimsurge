"""Publishes an agent's definition to Foundry from the code, and finds the published version that matches it.

The app uses only a version that matches its own code exactly, so a change made in the portal, or published
from another copy of the code, doesn't reach it (decisions.md).
"""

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


def publish(project, name: str, wanted) -> tuple[str, bool]:
    """The version matching `wanted`, creating it if there is none. True when it was created."""
    version = published_version(project, name, wanted)
    if version:
        return version, False
    return project.agents.create_version(agent_name=name, definition=wanted).version, True
