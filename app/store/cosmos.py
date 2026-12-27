"""Opening a Cosmos DB database without a key, for the connector and the working store."""

from collections.abc import Callable, Mapping

from azure.cosmos import CosmosClient
from azure.identity import AzureDeveloperCliCredential, ManagedIdentityCredential

# Cosmos DB adds these to every item.
SYSTEM_FIELDS = ("_rid", "_self", "_etag", "_attachments", "_ts")


def database_opener(env: Mapping[str, str], name: str) -> Callable | None:
    """A way to open the database `name` at COSMOS_ENDPOINT on first use, or None when there is no endpoint."""
    endpoint = env.get("COSMOS_ENDPOINT", "").strip()
    if not endpoint:
        return None

    def open_database():
        if env.get("WEBSITE_SITE_NAME"):  # on App Service: the web app's own identity
            credential = ManagedIdentityCredential()
        else:  # on your own machine: the account that ran `azd up`
            credential = AzureDeveloperCliCredential(tenant_id=env.get("AZURE_TENANT_ID", ""))
        return CosmosClient(endpoint, credential=credential).get_database_client(name)

    return open_database


def clean(item: dict) -> dict:
    return {key: value for key, value in item.items() if key not in SYSTEM_FIELDS}
