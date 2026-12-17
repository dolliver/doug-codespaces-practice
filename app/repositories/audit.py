from app.models import AuditEvent
from app.repositories.base import FirmRepository


class AuditRepository(FirmRepository[AuditEvent]):
    model = AuditEvent
