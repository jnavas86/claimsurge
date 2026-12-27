"""A claims system held in memory, for tests that also look inside its database."""

from app.connector import ClaimsSystem
from app.connector.claims_system import PARTITION_FIELDS
from app.store.memory import MemoryDatabase


def fake_claims_system() -> tuple[ClaimsSystem, MemoryDatabase]:
    database = MemoryDatabase(PARTITION_FIELDS)
    return ClaimsSystem(lambda: database), database
