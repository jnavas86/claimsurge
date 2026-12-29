"""ClaimSurge's agents. Setup publishes every one in AGENTS to Foundry, and the permission check reads them all."""

from dataclasses import dataclass

from app.agents import adjuster_assistant, coordinator, evidence, fraud, policyholder_assistant
from app.agents.adjuster_assistant import AdjusterAssistant
from app.agents.coordinator import Coordinator
from app.agents.evidence import EvidenceAgent
from app.agents.fraud import FraudAgent
from app.agents.policyholder_assistant import PolicyholderAssistant

# Each module has NAME and definition(model).
AGENTS = (coordinator, evidence, policyholder_assistant, adjuster_assistant, fraud)


@dataclass
class Team:
    """The agents that work a claim (app/claim_run.py), the adjuster's assistant (app/assistant_run.py) and the agent
    that compares claims with each other (app/siu_review.py)."""

    coordinator: Coordinator
    evidence: EvidenceAgent
    assistant: PolicyholderAssistant  # words the messages to a policyholder
    adjuster: AdjusterAssistant | None = None  # answers the adjuster's questions
    fraud: FraudAgent | None = None  # judges estimates that a rule found matching


def connect(project_endpoint: str, model: str, credential) -> Team:
    """The published agents. Each is looked up in Foundry on first use."""
    return Team(*(agent(project_endpoint, model, credential)
                  for agent in (Coordinator, EvidenceAgent, PolicyholderAssistant, AdjusterAssistant, FraudAgent)))
