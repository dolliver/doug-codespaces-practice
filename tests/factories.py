"""Small builders for test data. Each returns a flushed ORM object."""

from datetime import date
from itertools import count

from app.models import (
    CalendarEvent,
    Client,
    Document,
    DocumentVersion,
    Expense,
    Matter,
    TimeEntry,
    TrustTransaction,
    User,
)
from app.models.trust import TrustKind
from app.models.user import Role

_seq = count(1000)


# Creates and flushes a User in the given firm, lawyer role and 200 rate by default.
# The shared sequence gives each user a unique name and email so tests never collide.
def make_user(session, firm_id, role=Role.LAWYER, rate=200.0, **kw) -> User:
    n = next(_seq)
    user = User(firm_id=firm_id, name=kw.pop("name", f"User {n}"), email=f"user{n}@test", role=role,
                default_rate=rate, **kw)
    session.add(user)
    session.flush()
    return user


# Creates and flushes a Client for the firm with a unique default name and email.
# Tests override only the fields they care about through keyword arguments.
def make_client(session, firm_id, **kw) -> Client:
    n = next(_seq)
    client = Client(firm_id=firm_id, name=kw.pop("name", f"Client {n}"), email=kw.pop("email", f"c{n}@test"), **kw)
    session.add(client)
    session.flush()
    return client


# Creates and flushes a Matter for a client with a generated title and a fixed opened_on date.
# The fixed date keeps date-based assertions deterministic.
def make_matter(session, firm_id, client_id, **kw) -> Matter:
    n = next(_seq)
    matter = Matter(firm_id=firm_id, client_id=client_id, title=kw.pop("title", f"Matter {n}"),
                    opened_on=kw.pop("opened_on", date(2026, 1, 5)), **kw)
    session.add(matter)
    session.flush()
    return matter


# Creates and flushes a TimeEntry on the matter, copying the matter's firm id.
# Hours and rate default to round numbers so expected invoice amounts are easy to compute.
def make_time(session, matter: Matter, user_id, hours=1.0, rate=100.0, **kw) -> TimeEntry:
    entry = TimeEntry(firm_id=matter.firm_id, matter_id=matter.id, user_id=user_id,
                      worked_on=kw.pop("worked_on", date(2026, 3, 2)), hours=hours, rate=rate, **kw)
    session.add(entry)
    session.flush()
    return entry


# Creates and flushes an Expense on the matter, copying the matter's firm id.
# Gives billing tests a non-time line item without going through the API.
def make_expense(session, matter: Matter, amount=50.0, **kw) -> Expense:
    expense = Expense(firm_id=matter.firm_id, matter_id=matter.id,
                      incurred_on=kw.pop("incurred_on", date(2026, 3, 2)), amount=amount, **kw)
    session.add(expense)
    session.flush()
    return expense


# Creates and flushes a trust DEPOSIT transaction for a client.
# Shortcut for tests that need client trust funds to exist before the behaviour under test.
def make_deposit(session, firm_id, client_id, amount) -> TrustTransaction:
    tx = TrustTransaction(firm_id=firm_id, client_id=client_id, kind=TrustKind.DEPOSIT, amount=amount)
    session.add(tx)
    session.flush()
    return tx


# Creates a Document on the matter plus its first DocumentVersion, both flushed.
# The document is flushed first because the version needs its id for the foreign key and storage key.
def make_document(session, matter: Matter, filename="file.pdf", size=1000) -> Document:
    doc = Document(firm_id=matter.firm_id, matter_id=matter.id, title=filename, filename=filename,
                   content_type="application/pdf")
    session.add(doc)
    session.flush()
    session.add(DocumentVersion(firm_id=matter.firm_id, document_id=doc.id, version=1, size_bytes=size,
                                storage_key=f"k/{doc.id}"))
    session.flush()
    return doc


# Creates and flushes a CalendarEvent on the matter (a US-FED hearing by default).
# Gives deadline tests a trigger event without calling the calendar API.
def make_event(session, matter: Matter, starts_on, kind="hearing", jurisdiction="US-FED") -> CalendarEvent:
    event = CalendarEvent(firm_id=matter.firm_id, matter_id=matter.id, title="Hearing", kind=kind,
                          starts_on=starts_on, jurisdiction=jurisdiction)
    session.add(event)
    session.flush()
    return event
