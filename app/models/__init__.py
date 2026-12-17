"""ORM models. Importing this package registers every table on Base.metadata."""

from app.models.audit import AuditEvent
from app.models.billing import Expense, Invoice, InvoiceLine, Payment, TimeEntry
from app.models.calendar import CalendarEvent, Deadline
from app.models.client import Client
from app.models.document import Document, DocumentVersion
from app.models.firm import Firm
from app.models.job import Job, Notification
from app.models.matter import Matter, MatterAccess, MatterRate
from app.models.trust import TrustTransaction
from app.models.user import User

__all__ = [
    "AuditEvent",
    "CalendarEvent",
    "Client",
    "Deadline",
    "Document",
    "DocumentVersion",
    "Expense",
    "Firm",
    "Invoice",
    "InvoiceLine",
    "Job",
    "Matter",
    "MatterAccess",
    "MatterRate",
    "Notification",
    "Payment",
    "TimeEntry",
    "TrustTransaction",
    "User",
]
