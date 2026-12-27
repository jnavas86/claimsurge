"""ClaimSurge's own working store: the cases it opens and works on, and the log of who opened them. It is not the
insurer's claims system."""

import os
import uuid
from collections.abc import Callable, Mapping
from functools import cached_property

from azure.cosmos.exceptions import CosmosResourceExistsError, CosmosResourceNotFoundError

from app.store.cosmos import clean, database_opener
from app.store.memory import MemoryDatabase

DATABASE = "working-store"
# Each container and the field Cosmos DB partitions it by. infra/core/data/cosmos.bicep creates them.
PARTITION_FIELDS = {"cases": "id", "access-log": "case_id"}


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

    def clear(self) -> None:
        for case in self.cases():
            self.remove_case(case["case_id"])
        for entry in self.access_log():
            self._access_log.delete_item(item=entry["id"], partition_key=entry["case_id"])
