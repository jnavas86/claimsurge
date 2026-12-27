"""The connector: the only code that reads or writes the insurer's claims system.

The claims system here is a stand-in, a database of its own in Azure Cosmos DB. A real insurer's system would
need a new connector and no other change. tests\\fast\\test_connector_boundary.py fails if anything else touches it.

The stand-in imagery source is here too (imagery.py): the insurer's other systems are reached the same way.
"""

from app.connector.claims_system import APPROVED, ClaimsSystem, ClaimsSystemError, connect, in_memory

__all__ = ["APPROVED", "ClaimsSystem", "ClaimsSystemError", "connect", "in_memory"]
