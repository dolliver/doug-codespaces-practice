from datetime import date, datetime, timezone

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from . import billing, deadlines, formatting, trust
from .db import connect, init_db

app = FastAPI(title="Ledgerly")
_conn = None


def get_conn():
    global _conn
    if _conn is None:
        _conn = connect()
        init_db(_conn)
    return _conn


def firm_id_header(x_firm_id: int = Header(...)) -> int:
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
    offset = page * page_size
    rows = conn.execute(
        "SELECT * FROM matter WHERE firm_id = ? ORDER BY id LIMIT ? OFFSET ?",
        (firm_id, page_size, offset),
    ).fetchall()
    return {"page": page, "items": [dict(r) for r in rows]}


@app.post("/matters", status_code=201)
def create_matter(body: MatterIn, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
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
    row = conn.execute(
        "SELECT * FROM matter WHERE id = ? AND firm_id = ?", (matter_id, firm_id)
    ).fetchone()
    if row is None:
        raise HTTPException(404, "matter not found")
    return dict(row)


# ---- time and billing ------------------------------------------------------

@app.post("/matters/{matter_id}/time-entries", status_code=201)
def add_time(matter_id: int, body: TimeEntryIn, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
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
    get_matter(matter_id, firm_id, conn)
    try:
        return billing.create_invoice(conn, firm_id, matter_id)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: int, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    inv = billing.get_invoice(conn, firm_id, invoice_id)
    if inv is None:
        raise HTTPException(404, "invoice not found")
    return inv


@app.get("/invoices/{invoice_id}/render", response_class=PlainTextResponse)
def render_invoice(invoice_id: int, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    inv = get_invoice(invoice_id, firm_id, conn)
    firm = dict(conn.execute("SELECT * FROM firm WHERE id = ?", (firm_id,)).fetchone())
    return formatting.render_invoice_text(firm, inv)


# ---- trust -----------------------------------------------------------------

def _validate_trust_client(conn, firm_id, client_id):
    client = conn.execute(
        "SELECT id FROM client WHERE id = ? AND firm_id = ?", (client_id, firm_id)
    ).fetchone()
    if client is None:
        raise HTTPException(404, "client not found")


@app.post("/trust/deposits", status_code=201)
def trust_deposit(body: TrustIn, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    _validate_trust_client(conn, firm_id, body.client_id)
    try:
        bal = trust.deposit(conn, firm_id, body.client_id, body.amount, body.memo)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"client_balance": bal}


@app.post("/trust/withdrawals", status_code=201)
def trust_withdraw(body: TrustIn, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    _validate_trust_client(conn, firm_id, body.client_id)
    try:
        bal = trust.withdraw(conn, firm_id, body.client_id, body.amount, body.memo)
    except trust.InsufficientFunds as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"client_balance": bal}


@app.get("/clients/{client_id}/trust-balance")
def trust_balance(client_id: int, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    return {"client_id": client_id, "balance": trust.client_trust_balance(conn, firm_id, client_id)}


# ---- deadlines -------------------------------------------------------------

@app.get("/deadlines/response")
def response_deadline(served_on: date, days: int = 10):
    return {"served_on": served_on, "days": days, "due_on": deadlines.response_deadline(served_on, days)}


# ---- documents -------------------------------------------------------------

@app.post("/matters/{matter_id}/documents", status_code=201)
def add_document(matter_id: int, body: DocumentIn, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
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
    get_matter(matter_id, firm_id, conn)
    rows = conn.execute(
        "SELECT * FROM document WHERE matter_id = ? AND firm_id = ? ORDER BY uploaded_at DESC",
        (matter_id, firm_id),
    ).fetchall()
    return [dict(r) for r in rows]


@app.get("/documents/{document_id}")
def get_document(document_id: int, firm_id=Depends(firm_id_header), conn=Depends(get_conn)):
    row = conn.execute("SELECT * FROM document WHERE id = ?", (document_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "document not found")
    return dict(row)
