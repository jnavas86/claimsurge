"""A database held in memory, with the Cosmos DB calls this app makes.

Local runs and the fast checks use it, so every screen works on a computer the database's network security
perimeter can't let in. It is gone when the app stops.
"""

import copy
from collections.abc import Mapping

from azure.cosmos.exceptions import CosmosResourceExistsError, CosmosResourceNotFoundError


class MemoryContainer:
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
        # Cosmos DB adds fields of its own, which the app removes.
        item = {**copy.deepcopy(body), "_etag": "made-up", "_ts": 0}
        self.items[body[self.partition_field], body["id"]] = item
        return copy.deepcopy(item)

    def read_item(self, item, partition_key):
        if (partition_key, item) not in self.items:
            raise CosmosResourceNotFoundError(message="Not found")
        return copy.deepcopy(self.items[partition_key, item])

    def query_items(self, query, enable_cross_partition_query):
        if query != "SELECT * FROM c" or not enable_cross_partition_query:
            raise ValueError(f"The in-memory database can't run this query: {query}")
        return [copy.deepcopy(item) for item in list(self.items.values())]

    def delete_item(self, item, partition_key):
        self.read_item(item, partition_key)
        self.writes += 1
        del self.items[partition_key, item]


class MemoryDatabase:
    def __init__(self, partition_fields: Mapping[str, str]):
        self.containers = {name: MemoryContainer(field) for name, field in partition_fields.items()}

    def get_container_client(self, name):
        return self.containers[name]
