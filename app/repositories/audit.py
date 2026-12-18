"""Repository for the per-firm audit trail."""

from app.models import AuditEvent
from app.repositories.base import FirmRepository


class AuditRepository(FirmRepository[AuditEvent]):
    """Read and append AuditEvent rows for one firm.

    Inherits firm-scoped get/list/add; it flushes but never commits, so events land in the caller's transaction.
    """

    model = AuditEvent
