"""ClaimSurge's agents. Setup publishes every one in AGENTS to Foundry, and the permission check reads them all."""

from dataclasses import dataclass

from app.agents import coordinator, evidence, policyholder_assistant
from app.agents.coordinator import Coordinator
from app.agents.evidence import EvidenceAgent
from app.agents.policyholder_assistant import PolicyholderAssistant

AGENTS = (coordinator, evidence, policyholder_assistant)  # each module has NAME and definition(model)


@dataclass
class Team:
    """The agents that work a claim (app/claim_run.py)."""

    coordinator: Coordinator
    evidence: EvidenceAgent
    assistant: PolicyholderAssistant


def connect(project_endpoint: str, model: str, credential) -> Team:
    """The published agents. Each is looked up in Foundry on first use."""
    return Team(*(agent(project_endpoint, model, credential)
                  for agent in (Coordinator, EvidenceAgent, PolicyholderAssistant)))
