"""The connector: the only code that reads or writes the insurer's claims system.

The claims system here is a stand-in, a database of its own in Azure Cosmos DB. A real insurer's system would
need a new connector and no other change. tests\\fast\\test_connector_boundary.py fails if anything else touches it.
"""

from app.connector.claims_system import APPROVED, ClaimsSystem, ClaimsSystemError, connect

__all__ = ["APPROVED", "ClaimsSystem", "ClaimsSystemError", "connect"]
