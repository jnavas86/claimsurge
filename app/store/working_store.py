"""ClaimSurge's own working store: the cases it opens and works on, the log of who opened them, and what the results
view keeps. It is not the insurer's claims system."""

import os
import uuid
from collections.abc import Callable, Mapping
from functools import cached_property

from azure.cosmos.exceptions import CosmosResourceExistsError, CosmosResourceNotFoundError

from app.store.cosmos import clean, database_opener
from app.store.memory import MemoryDatabase

DATABASE = "working-store"
# Each container and the field Cosmos DB partitions it by. infra/core/data/cosmos.bicep creates them.
PARTITION_FIELDS = {"cases": "id", "access-log": "case_id", "results": "case_id"}
# The results container also keeps the SIU reviews, under this in place of a case number, so no new container.
REVIEWS = "siu-reviews"


def connect(env: Mapping[str, str] = os.environ) -> "WorkingStore | None":
    """The working store at COSMOS_ENDPOINT, or None when there is none. Signs in on first use, without a key."""
    opener = database_opener(env, DATABASE)
    return WorkingStore(opener) if opener else None


def in_memory() -> "WorkingStore":
    database = MemoryDatabase(PARTITION_FIELDS)
    return WorkingStore(lambda: database)


class WorkingStore:
    def __init__(self, open_database: Callable):
        self._open_database = open_database

    @cached_property
    def _database(self):
        return self._open_database()

    @cached_property
    def _container(self):
        return self._database.get_container_client("cases")

    @cached_property
    def _access_log(self):
        return self._database.get_container_client("access-log")

    @cached_property
    def _results(self):
        return self._database.get_container_client("results")

    def cases(self) -> list[dict]:
        """Every case, in case number order."""
        items = self._container.query_items("SELECT * FROM c", enable_cross_partition_query=True)
        return sorted((clean(item) for item in items), key=lambda case: case["case_id"])

    def case(self, case_id: str) -> dict | None:
        try:
            return clean(self._container.read_item(item=case_id, partition_key=case_id))
        except CosmosResourceNotFoundError:
            return None

    def add_case(self, case: dict) -> bool:
        """Stores a new case. False, and nothing changes, when that case number is taken."""
        try:
            self._container.create_item({**case, "id": case["case_id"]})
        except CosmosResourceExistsError:
            return False
        return True

    def save_case(self, case: dict) -> None:
        """Stores a case's changes."""
        self._container.upsert_item({**case, "id": case["case_id"]})

    def remove_case(self, case_id: str) -> None:
        try:
            self._container.delete_item(item=case_id, partition_key=case_id)
        except CosmosResourceNotFoundError:
            pass

    def log_access(self, entry: dict) -> None:
        """Adds one open or refusal to the access log. An entry is its own record, so saving a case can't lose it."""
        self._access_log.create_item({**entry, "id": uuid.uuid4().hex})

    def access_log(self) -> list[dict]:
        """Every open and refusal, oldest first."""
        items = self._access_log.query_items("SELECT * FROM c", enable_cross_partition_query=True)
        return sorted((clean(item) for item in items), key=lambda entry: entry["at"])

    def remove_access_log(self, case_id: str) -> None:
        for entry in self.access_log():
            if entry["case_id"] == case_id:
                self._access_log.delete_item(item=entry["id"], partition_key=case_id)

    def save_result(self, item: dict) -> None:
        """Stores a claim's timing or a correction (app/results.py), replacing the one with the same id."""
        self._results.upsert_item(item)

    def result(self, case_id: str, item_id: str) -> dict | None:
        try:
            return clean(self._results.read_item(item=item_id, partition_key=case_id))
        except CosmosResourceNotFoundError:
            return None

    def results(self) -> list[dict]:
        items = self._results.query_items("SELECT * FROM c", enable_cross_partition_query=True)
        return [clean(item) for item in items]

    def remove_results(self, case_id: str) -> None:
        for item in self.results():
            if item["case_id"] == case_id:
                self._results.delete_item(item=item["id"], partition_key=case_id)

    def reviews(self) -> list[dict]:
        """Every SIU review with the investigator's notes, oldest first (app/siu_review.py)."""
        return sorted((item for item in self.results() if item["type"] == "review"), key=lambda each: each["opened_at"])

    def review(self, review_id: str) -> dict | None:
        return self.result(REVIEWS, review_id)

    def save_review(self, review: dict) -> None:
        """Stores a review. Reset demo clears it with the other results."""
        self.save_result({**review, "case_id": REVIEWS, "type": "review"})

    def model_use(self, day: str) -> float:
        """What the models cost on `day`, in US dollars, kept for the daily limit (app/model_use.py)."""
        item = self.result(_use_id(day), _use_id(day))
        return item["usd"] if item else 0.0

    def save_model_use(self, day: str, usd: float) -> None:
        self.save_result({"id": _use_id(day), "case_id": _use_id(day), "type": "model_use", "usd": usd})

    def remove_model_use(self, day: str) -> None:
        self.remove_results(_use_id(day))

    def clear(self) -> None:
        for case in self.cases():
            self.remove_case(case["case_id"])
        for entry in self.access_log():
            self._access_log.delete_item(item=entry["id"], partition_key=entry["case_id"])
        for item in self.results():
            if item["type"] != "model_use":  # a reset doesn't give the day's model use back
                self._results.delete_item(item=item["id"], partition_key=item["case_id"])


def _use_id(day: str) -> str:
    return f"model-use-{day}"
