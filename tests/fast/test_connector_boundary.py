"""Fails if anything other than app\\connector touches the claims system.

Reading the code, this looks for the two ways in: the Cosmos DB library, and the claims database's name.
The working store (app\\store) uses the library for its own database, so there only the name is looked for.
"""

import ast
from pathlib import Path

import pytest

from app.connector.claims_system import DATABASE

ROOT = Path(__file__).parents[2]
CONNECTOR = ROOT / "app" / "connector"
WORKING_STORE = ROOT / "app" / "store"
CHECKED = [path for folder in ("app", "scripts") for path in (ROOT / folder).rglob("*.py")]


def problems(source: str, library_allowed: bool = False) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules = [f"{node.module}.{alias.name}" for alias in node.names]
        else:
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and DATABASE in node.value:
                found.append(f"line {node.lineno} names the claims database")
            continue
        uses_library = any(module == "azure.cosmos" or module.startswith("azure.cosmos.") for module in modules)
        if uses_library and not library_allowed:
            found.append(f"line {node.lineno} imports the Cosmos DB library")
    return found


def test_only_the_connector_touches_the_claims_system():
    outside = [path for path in CHECKED if CONNECTOR not in path.parents]
    assert len(outside) < len(CHECKED), "the connector wasn't found, so nothing was checked"
    broken = {
        str(path.relative_to(ROOT)): problems(path.read_text(encoding="utf-8"), WORKING_STORE in path.parents)
        for path in outside
    }
    broken = {path: found for path, found in broken.items() if found}
    assert not broken, f"Only app\\connector may touch the claims system: {broken}"


@pytest.mark.parametrize(
    "source",
    [
        "from azure.cosmos import CosmosClient",
        "import azure.cosmos.aio",
        "from azure import cosmos",
        f"client.get_database_client('{DATABASE}')",
        f"url = f'{{endpoint}}/dbs/{DATABASE}/colls/claims'",
    ],
)
def test_the_check_catches_each_way_in(source):
    assert problems(source)


def test_the_working_store_may_use_the_library_but_never_name_the_claims_database():
    assert not problems("from azure.cosmos import CosmosClient", library_allowed=True)
    assert problems(f"client.get_database_client('{DATABASE}')", library_allowed=True)
