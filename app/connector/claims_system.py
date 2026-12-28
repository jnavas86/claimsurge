"""Reads and writes the stand-in claims system: policies, claims, decisions and payment requests."""

import os
import uuid
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from functools import cached_property

from azure.cosmos.exceptions import CosmosResourceExistsError, CosmosResourceNotFoundError

from app.store.cosmos import clean, database_opener
from app.store.memory import MemoryDatabase

DATABASE = "insurer-claims"
APPROVED = "approved"  # the decision outcome that can be paid

# Each container and the field Cosmos DB partitions it by. infra/core/data/cosmos.bicep creates them.
PARTITION_FIELDS = {"policies": "id", "claims": "id", "decisions": "claim_id", "payment-requests": "claim_id"}


class ClaimsSystemError(Exception):
    """The claims system refused a write: something is missing, or it is done already."""


def connect(env: Mapping[str, str] = os.environ) -> "ClaimsSystem | None":
    """The claims system at COSMOS_ENDPOINT, or None when there is none. Signs in on first use, without a key."""
    opener = database_opener(env, DATABASE)
    return ClaimsSystem(opener) if opener else None


def in_memory() -> "ClaimsSystem":
    """A claims system held in memory, for local runs and the fast checks."""
    database = MemoryDatabase(PARTITION_FIELDS)
    return ClaimsSystem(lambda: database)


class ClaimsSystem:
    def __init__(self, open_database: Callable):
        self._open_database = open_database

    @cached_property
    def _database(self):
        return self._open_database()

    # Reading

    def policies(self) -> list[dict]:
        return sorted(self._all("policies"), key=lambda policy: policy["policy_id"])

    def policy(self, policy_id: str) -> dict | None:
        return self._read("policies", policy_id, policy_id)

    def claims(self) -> list[dict]:
        """Every claim, oldest first, with its decisions and payment requests."""
        claims = sorted(self._all("claims"), key=lambda claim: claim["filed_at"])
        if not claims:
            return []
        decisions = sorted(self._all("decisions"), key=lambda decision: decision["decided_at"])
        payments = sorted(self._all("payment-requests"), key=lambda payment: payment["requested_at"])
        return [
            {
                **claim,
                "decisions": [d for d in decisions if d["claim_id"] == claim["claim_id"]],
                "payment_requests": [p for p in payments if p["claim_id"] == claim["claim_id"]],
            }
            for claim in claims
        ]

    def claim(self, claim_id: str) -> dict | None:
        """One claim with its decisions and payment requests."""
        return next((claim for claim in self.claims() if claim["claim_id"] == claim_id), None)

    # Writing

    def file_claim(
        self, claim_id: str, *, policy_id: str, loss_date: str, description: str, notice_received: str | None = None
    ) -> dict:
        """`notice_received` is the day the insurer was told of the claim, where that was before it was filed."""
        if self.policy(policy_id) is None:
            raise ClaimsSystemError(f"There is no policy {policy_id}.")
        claim = {
            "id": claim_id,
            "claim_id": claim_id,
            "policy_id": policy_id,
            "loss_date": loss_date,
            "description": description,
            "filed_at": _now(),
        }
        if notice_received:
            claim["notice_received"] = notice_received
        return self._create("claims", claim, f"Claim {claim_id} is already on file.")

    def record_decision(
        self,
        claim_id: str,
        *,
        outcome: str,
        amount: float,
        adjuster: str,
        kind: str = "payment",
        recommended: float | None = None,
        reason: str = "",
        documents: list[str] = (),
        checks: list[str] = (),
    ) -> dict:
        """What a named adjuster decided about one payment of a claim, such as its advance or its repair. Each
        payment is approved once. `checks` are those an approved advance passed. No agent gets a tool that calls
        this."""
        if not adjuster.strip():
            raise ClaimsSystemError("A decision needs the name of the adjuster who made it.")
        if amount < 0:
            raise ClaimsSystemError("An amount can't be below zero.")
        if self._read("claims", claim_id, claim_id) is None:
            raise ClaimsSystemError(f"There is no claim {claim_id}.")
        # An approval's number comes from the claim and the payment, so a second one is refused.
        number = f"{claim_id}-{kind}" if outcome == APPROVED else uuid.uuid4().hex[:12]
        decision = {
            "id": f"DEC-{number}",
            "claim_id": claim_id,
            "kind": kind,
            "outcome": outcome,
            "amount": amount,
            "recommended_amount": recommended,
            "decided_by": adjuster.strip(),
            "reason": reason,
            "documents": list(documents),
            "decided_at": _now(),
        }
        if checks:
            decision["checks"] = list(checks)
        return self._create("decisions", decision, "That payment is already approved.")

    def request_payment(self, claim_id: str, decision_id: str) -> dict:
        """Asks the claims system to pay the amount an adjuster approved, once for each approval."""
        decision = self._read("decisions", decision_id, claim_id)
        if decision is None or decision["outcome"] != APPROVED or not decision["amount"] > 0:
            raise ClaimsSystemError("Only an amount that an adjuster approved can be paid.")
        payment = {
            "id": f"PAY-{decision_id}",  # one payment per approval: a second request is refused
            "claim_id": claim_id,
            "decision_id": decision_id,
            "amount": decision["amount"],
            "requested_by": decision["decided_by"],
            "requested_at": _now(),
        }
        return self._create("payment-requests", payment, "That approval already has a payment request.")

    # The demo's sample data and reset

    def load_policies(self, policies: list[dict]) -> None:
        """Puts the sample policies in place, writing only the ones that are missing or differ."""
        stored = {policy["id"]: policy for policy in self._all("policies")}
        container = self._container("policies")
        for policy in policies:
            item = {**policy, "id": policy["policy_id"]}
            if stored.get(item["id"]) != item:
                container.upsert_item(item)

    def clear_claims(self) -> None:
        """Removes every claim, decision and payment request. Policies stay."""
        for name in ("payment-requests", "decisions", "claims"):
            for item in self._all(name):
                self._delete(name, item)

    def remove_claim(self, claim_id: str) -> None:
        """Removes one claim with its decisions and payment requests. For the setup check's own test claim."""
        for name in ("payment-requests", "decisions", "claims"):
            for item in self._all(name):
                if item["claim_id"] == claim_id:
                    self._delete(name, item)

    # Cosmos DB

    def _container(self, name: str):
        return self._database.get_container_client(name)

    def _all(self, name: str) -> list[dict]:
        items = self._container(name).query_items("SELECT * FROM c", enable_cross_partition_query=True)
        return [clean(item) for item in items]

    def _read(self, name: str, item_id: str, partition_key: str) -> dict | None:
        try:
            return clean(self._container(name).read_item(item=item_id, partition_key=partition_key))
        except CosmosResourceNotFoundError:
            return None

    def _create(self, name: str, item: dict, already_there: str) -> dict:
        try:
            return clean(self._container(name).create_item(item))
        except CosmosResourceExistsError as error:
            raise ClaimsSystemError(already_there) from error

    def _delete(self, name: str, item: dict) -> None:
        self._container(name).delete_item(item=item["id"], partition_key=item[PARTITION_FIELDS[name]])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
