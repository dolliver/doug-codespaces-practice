"""Define Ledgerly's FastAPI HTTP surface.

This module coordinates firm-scoped requests with database and domain helpers,
so API behavior stays consistent across matters, billing, trust, and documents.
"""

from datetime import date, datetime, timezone

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from . import billing, deadlines, formatting, trust
from .db import connect, init_db

app = FastAPI(title="Ledgerly")
_conn = None


def get_conn():
    # Lazily create the shared database connection for request dependencies.
    # This keeps startup light while ensuring the schema is initialized once.
    # The connection then supports all ledger and document operations.
    global _conn
    if _conn is None:
        _conn = connect()
        init_db(_conn)
    return _conn


def firm_id_header(x_firm_id: int = Header(...)) -> int:
    # Read the required firm identifier from the request header.
    # This dependency gives every route a consistent tenant boundary.
    # It prevents operations from crossing firm-specific data.
    return x_firm_id


class MatterIn(BaseModel):
    client_id: int
    title: str


class TimeEntryIn(BaseModel):
    user_id: int
    worked_on: date
    hours: float
    description: str = ""


class TrustIn(BaseModel):
    client_id: int
    amount: float
    memo: str = ""


class DocumentIn(BaseModel):
    filename: str
    content_type: str
    size_bytes: int


# ---- matters ---------------------------------------------------------------

@app.get("/matters")
def list_matters(page: int = 1, page_size: int = 20, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    # List a page of matters belonging to the requesting firm.
    # Pagination keeps large matter sets manageable for API consumers.
    # The firm filter makes this list part of the tenant-scoped workflow.
    offset = page * page_size
    rows = conn.execute(
        "SELECT * FROM matter WHERE firm_id = ? ORDER BY id LIMIT ? OFFSET ?",
        (firm_id, page_size, offset),
    ).fetchall()
    return {"page": page, "items": [dict(r) for r in rows]}


@app.post("/matters", status_code=201)
def create_matter(body: MatterIn, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    # Create a matter for a client in the requesting firm.
    # The client check prevents orphaned matters and invalid tenant links.
    # This starts the matter lifecycle used by time, invoices, and documents.
    client = conn.execute(
        "SELECT id FROM client WHERE id = ? AND firm_id = ?", (body.client_id, firm_id)
    ).fetchone()
    if client is None:
        raise HTTPException(404, "client not found")
    cur = conn.execute(
        "INSERT INTO matter (firm_id, client_id, title, opened_on) VALUES (?, ?, ?, ?)",
        (firm_id, body.client_id, body.title, date.today().isoformat()),
    )
    conn.commit()
    return {"id": cur.lastrowid}


@app.get("/matters/{matter_id}")
def get_matter(matter_id: int, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    # Fetch one matter within the requesting firm's tenant boundary.
    # It provides a shared not-found response for matter-dependent routes.
    # Other endpoints use it to validate matter access before changing data.
    row = conn.execute(
        "SELECT * FROM matter WHERE id = ? AND firm_id = ?", (matter_id, firm_id)
    ).fetchone()
    if row is None:
        raise HTTPException(404, "matter not found")
    return dict(row)


# ---- time and billing ------------------------------------------------------

@app.post("/matters/{matter_id}/time-entries", status_code=201)
def add_time(matter_id: int, body: TimeEntryIn, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    # Add a time entry to a validated matter.
    # Domain validation is delegated to billing so rules stay centralized.
    # The entry becomes input for later invoice generation.
    get_matter(matter_id, firm_id, conn)
    try:
        entry_id = billing.add_time_entry(
            conn, firm_id, matter_id, body.user_id, body.worked_on.isoformat(), body.hours, body.description
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"id": entry_id}


@app.post("/matters/{matter_id}/invoices", status_code=201)
def create_invoice(matter_id: int, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    # Generate an invoice from a validated matter's billable entries.
    # Billing owns the calculation and persistence rules for consistency.
    # This route exposes the resulting invoice to the broader ledger workflow.
    get_matter(matter_id, firm_id, conn)
    try:
        return billing.create_invoice(conn, firm_id, matter_id)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: int, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    # Retrieve an invoice for the requesting firm.
    # Billing provides the tenant-aware lookup and data shape.
    # This shared route supports direct access and invoice rendering.
    inv = billing.get_invoice(conn, firm_id, invoice_id)
    if inv is None:
        raise HTTPException(404, "invoice not found")
    return inv


@app.get("/invoices/{invoice_id}/render", response_class=PlainTextResponse)
def render_invoice(invoice_id: int, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    # Render a firm's invoice as plain text for display or download.
    # It combines tenant details with the invoice data from the shared lookup.
    # Formatting remains isolated so API and presentation concerns stay separate.
    inv = get_invoice(invoice_id, firm_id, conn)
    firm = dict(conn.execute("SELECT * FROM firm WHERE id = ?", (firm_id,)).fetchone())
    return formatting.render_invoice_text(firm, inv)


# ---- trust -----------------------------------------------------------------

@app.post("/trust/deposits", status_code=201)
def trust_deposit(body: TrustIn, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    # Record a trust deposit for a client in the requesting firm.
    # Domain validation and balance updates are delegated to the trust module.
    # Returning the balance gives callers immediate ledger state.
    try:
        bal = trust.deposit(conn, firm_id, body.client_id, body.amount, body.memo)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"client_balance": bal}


@app.post("/trust/withdrawals", status_code=201)
def trust_withdraw(body: TrustIn, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    # Record a trust withdrawal with domain-level balance checks.
    # Distinct errors preserve the difference between insufficient funds and bad input.
    # This keeps trust balances accurate within the firm's client ledger.
    try:
        bal = trust.withdraw(conn, firm_id, body.client_id, body.amount, body.memo)
    except trust.InsufficientFunds as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"client_balance": bal}


@app.get("/clients/{client_id}/trust-balance")
def trust_balance(client_id: int, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    # Return the current trust balance for a firm-specific client.
    # The trust module owns balance calculation and tenant checks.
    # This read-only endpoint supports account review without changing ledger data.
    return {"client_id": client_id, "balance": trust.client_trust_balance(conn, firm_id, client_id)}


# ---- deadlines -------------------------------------------------------------

@app.get("/deadlines/response")
def response_deadline(served_on: date, days: int = 10):
    # Calculate a response deadline from service date and allowed days.
    # The deadline module centralizes calendar-specific business rules.
    # This endpoint exposes those rules without coupling callers to their implementation.
    return {"served_on": served_on, "days": days, "due_on": deadlines.response_deadline(served_on, days)}


# ---- documents -------------------------------------------------------------

@app.post("/matters/{matter_id}/documents", status_code=201)
def add_document(matter_id: int, body: DocumentIn, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    # Add document metadata to a validated matter.
    # A UTC upload timestamp provides a stable audit trail for the record.
    # This links document management to the matter lifecycle.
    get_matter(matter_id, firm_id, conn)
    cur = conn.execute(
        "INSERT INTO document (firm_id, matter_id, filename, content_type, size_bytes, uploaded_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (firm_id, matter_id, body.filename, body.content_type, body.size_bytes,
         datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    return {"id": cur.lastrowid}


@app.get("/matters/{matter_id}/documents")
def list_documents(matter_id: int, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    # List documents attached to a validated matter.
    # Newest-first ordering makes recent uploads easy to find.
    # The firm and matter filters keep document access tenant-scoped.
    get_matter(matter_id, firm_id, conn)
    rows = conn.execute(
        "SELECT * FROM document WHERE matter_id = ? AND firm_id = ? ORDER BY uploaded_at DESC",
        (matter_id, firm_id),
    ).fetchall()
    return [dict(r) for r in rows]


@app.get("/documents/{document_id}")
def get_document(document_id: int, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    # Fetch a document record by identifier.
    # The explicit not-found response gives callers a stable API result.
    # This endpoint complements matter-scoped document listing.
    row = conn.execute("SELECT * FROM document WHERE id = ?", (document_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "document not found")
    return dict(row)
