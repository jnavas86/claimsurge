"""ClaimSurge's own working store: the cases it opens and works on. It is not the insurer's claims system."""

import os
from collections.abc import Callable, Mapping
from functools import cached_property

from azure.cosmos.exceptions import CosmosResourceExistsError, CosmosResourceNotFoundError

from app.store.cosmos import clean, database_opener
from app.store.memory import MemoryDatabase

DATABASE = "working-store"
# Each container and the field Cosmos DB partitions it by. infra/core/data/cosmos.bicep creates them.
PARTITION_FIELDS = {"cases": "id"}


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
    def _container(self):
        return self._open_database().get_container_client("cases")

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

    def update_case(self, case: dict) -> None:
        """Saves a case that is already there, such as with its checklist and log."""
        self._container.upsert_item({**case, "id": case["case_id"]})

    def remove_case(self, case_id: str) -> None:
        try:
            self._container.delete_item(item=case_id, partition_key=case_id)
        except CosmosResourceNotFoundError:
            pass

    def clear(self) -> None:
        for case in self.cases():
            self.remove_case(case["case_id"])
