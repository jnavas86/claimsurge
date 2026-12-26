"""An in-memory stand-in for the Cosmos DB calls the connector makes, so tests touch nothing in Azure."""

import copy

from azure.cosmos.exceptions import CosmosResourceExistsError, CosmosResourceNotFoundError

from app.connector import ClaimsSystem
from app.connector.claims_system import PARTITION_FIELDS


class FakeContainer:
    def __init__(self, partition_field: str):
        self.partition_field = partition_field
        self.items = {}  # (partition key, id) -> item
        self.writes = 0

    def create_item(self, body):
        if (body[self.partition_field], body["id"]) in self.items:
            raise CosmosResourceExistsError(message="Conflict")
        return self.upsert_item(body)

    def upsert_item(self, body):
        self.writes += 1
        # Cosmos DB adds fields of its own, which the connector removes.
        item = {**copy.deepcopy(body), "_etag": "made-up", "_ts": 0}
        self.items[body[self.partition_field], body["id"]] = item
        return copy.deepcopy(item)

    def read_item(self, item, partition_key):
        if (partition_key, item) not in self.items:
            raise CosmosResourceNotFoundError(message="Not found")
        return copy.deepcopy(self.items[partition_key, item])

    def query_items(self, query, enable_cross_partition_query):
        assert query == "SELECT * FROM c" and enable_cross_partition_query
        return [copy.deepcopy(item) for item in list(self.items.values())]

    def delete_item(self, item, partition_key):
        self.read_item(item, partition_key)
        self.writes += 1
        del self.items[partition_key, item]


class FakeDatabase:
    def __init__(self):
        self.containers = {name: FakeContainer(field) for name, field in PARTITION_FIELDS.items()}

    def get_container_client(self, name):
        return self.containers[name]


def fake_claims_system() -> tuple[ClaimsSystem, FakeDatabase]:
    database = FakeDatabase()
    return ClaimsSystem(lambda: database), database
