"""Opening a Cosmos DB database without a key, for the connector and the working store."""

from collections.abc import Callable, Mapping

from azure.cosmos import CosmosClient

from app.settings import azure_credential

# Cosmos DB adds these to every item.
SYSTEM_FIELDS = ("_rid", "_self", "_etag", "_attachments", "_ts")


def database_opener(env: Mapping[str, str], name: str) -> Callable | None:
    """A way to open the database `name` at COSMOS_ENDPOINT on first use, or None when there is no endpoint."""
    endpoint = env.get("COSMOS_ENDPOINT", "").strip()
    if not endpoint:
        return None

    def open_database():
        return CosmosClient(endpoint, credential=azure_credential(env)).get_database_client(name)

    return open_database


def clean(item: dict) -> dict:
    return {key: value for key, value in item.items() if key not in SYSTEM_FIELDS}
