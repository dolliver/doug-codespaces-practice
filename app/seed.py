"""Demo data: three firms (US, Ireland, Spain).

    python -m app.seed

WARNING: running it DROPS all tables (and schema_version) in the DB that LEDGERLY_DATABASE_URL points to,
then re-migrates and seeds. Never run it against a database you care about.
"""

from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.core.db import Base, SessionLocal, engine
from app.models import (
    CalendarEvent,
    Client,
    Deadline,
    Document,
    DocumentVersion,
    Firm,
    Matter,
    TimeEntry,
    TrustTransaction,
    User,
)
from app.models.trust import TrustKind
from app.models.user import Role
from app.rules.deadline_rules import RULES, compute_due_date


def seed(session: Session) -> None:
    """Insert the base fixtures: 3 firms (US, IE, ES), their users, clients and one matter per client.

    Fixed ids so docs, tests and manual curl examples can rely on them; flushes but does not commit.
    """
    session.add_all(
        [
            Firm(id=1, name="Harper & Cole LLP", country="US", locale="en_US", jurisdiction="US-FED"),
            Firm(id=2, name="Byrne Solicitors", country="IE", locale="en_IE", jurisdiction="IE"),
            Firm(id=3, name="Ruiz Abogados", country="ES", locale="es_ES", jurisdiction="ES"),
        ]
    )
    session.flush()
    session.add_all(
        [
            User(id=1, firm_id=1, name="Dana Harper", email="dana@hc.test", role=Role.OWNER, default_rate=350.0),
            User(id=2, firm_id=1, name="Sam Cole", email="sam@hc.test", role=Role.LAWYER, default_rate=215.5),
            User(id=3, firm_id=2, name="Aoife Byrne", email="aoife@byrne.test", role=Role.OWNER, default_rate=280.0),
            User(id=4, firm_id=1, name="Priya Shah", email="priya@hc.test", role=Role.STAFF, default_rate=120.0),
            User(id=5, firm_id=3, name="Lucía Ruiz", email="lucia@ruiz.test", role=Role.OWNER, default_rate=240.0),
        ]
    )
    session.flush()
    session.add_all(
        [
            Client(id=1, firm_id=1, name="Acme Corp", email="legal@acme.test", kind="company"),
            Client(id=2, firm_id=1, name="Jordan Reyes", email="jordan@example.test"),
            Client(id=3, firm_id=2, name="Murphy Haulage Ltd", email="accounts@murphy.test", kind="company"),
            Client(id=4, firm_id=3, name="Construcciones Vega SL", email="admin@vega.test", kind="company"),
        ]
    )
    session.flush()
    today = date.today()
    session.add_all(
        [
            Matter(id=1, firm_id=1, client_id=1, title="Acme v. Widgetco", practice_area="Litigation",
                   responsible_lawyer_id=2, opened_on=today),
            Matter(id=2, firm_id=1, client_id=2, title="Reyes estate", practice_area="Probate",
                   responsible_lawyer_id=1, opened_on=today),
            Matter(id=3, firm_id=2, client_id=3, title="Murphy lease dispute", practice_area="Property",
                   responsible_lawyer_id=3, opened_on=today),
            Matter(id=4, firm_id=3, client_id=4, title="Vega - reclamación de cantidad", practice_area="Civil",
                   responsible_lawyer_id=5, opened_on=today),
        ]
    )
    session.flush()


def seed_demo_activity(session: Session) -> None:
    """Extra rows so the API has something to show when run locally.

    Adds time entries, a trust deposit, documents with versions, a hearing and its rule-based deadline; flushes
    only.
    """
    today = date.today()
    session.add_all(
        [
            TimeEntry(firm_id=1, matter_id=1, user_id=2, worked_on=today - timedelta(days=3), hours=2.5,
                      rate=215.5, description="Draft motion to dismiss"),
            TimeEntry(firm_id=1, matter_id=1, user_id=1, worked_on=today - timedelta(days=2), hours=1.0,
                      rate=350.0, description="Review motion"),
            TimeEntry(firm_id=2, matter_id=3, user_id=3, worked_on=today - timedelta(days=1), hours=3.0,
                      rate=280.0, description="Consultation"),
            TrustTransaction(firm_id=1, client_id=1, kind=TrustKind.DEPOSIT, amount=5000.0, memo="Retainer"),
            Document(id=1, firm_id=1, matter_id=1, title="Complaint", filename="acme-complaint.pdf",
                     content_type="application/pdf", uploaded_by_id=2),
            Document(id=2, firm_id=2, matter_id=3, title="Lease", filename="murphy-lease-2019.pdf",
                     content_type="application/pdf", uploaded_by_id=3),
        ]
    )
    session.flush()
    session.add_all(
        [
            DocumentVersion(firm_id=1, document_id=1, version=1, size_bytes=184_220,
                            storage_key="firms/1/matters/1/acme-complaint.pdf"),
            DocumentVersion(firm_id=2, document_id=2, version=1, size_bytes=402_118,
                            storage_key="firms/2/matters/3/murphy-lease-2019.pdf"),
        ]
    )
    hearing = CalendarEvent(firm_id=1, matter_id=1, title="Motion hearing", kind="hearing",
                            starts_on=today + timedelta(days=45), jurisdiction="US-FED")
    session.add(hearing)
    session.flush()
    rule = RULES["PRETRIAL-BRIEF"]
    session.add(
        Deadline(firm_id=1, matter_id=1, event_id=hearing.id, title=f"{rule.title} (Motion hearing)",
                 rule_code=rule.code, jurisdiction="US-FED", trigger_date=hearing.starts_on,
                 due_on=compute_due_date(rule, hearing.starts_on, "US-FED"))
    )
    session.flush()


if __name__ == "__main__":
    import app.models  # noqa: F401
    from app.core.migrate import migrate

    Base.metadata.drop_all(engine)
    with engine.begin() as conn:
        conn.exec_driver_sql("DROP TABLE IF EXISTS schema_version")
    migrate(engine)
    with SessionLocal() as s:
        seed(s)
        seed_demo_activity(s)
        s.commit()
    print("seeded ledgerly.db")
