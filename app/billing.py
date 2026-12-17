from datetime import date
from decimal import Decimal, ROUND_HALF_UP

TAX_RATE = 0.0825  # sales tax on legal services
CENT = Decimal("0.01")


def round_cents(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def add_time_entry(conn, firm_id, matter_id, user_id, worked_on, hours, description=""):
    user = conn.execute(
        "SELECT hourly_rate FROM user WHERE id = ? AND firm_id = ?", (user_id, firm_id)
    ).fetchone()
    if user is None:
        raise ValueError("unknown user")
    cur = conn.execute(
        "INSERT INTO time_entry (firm_id, matter_id, user_id, worked_on, hours, rate, description)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (firm_id, matter_id, user_id, worked_on, hours, user["hourly_rate"], description),
    )
    conn.commit()
    return cur.lastrowid


def next_invoice_number(conn, firm_id):
    row = conn.execute("SELECT COUNT(*) AS n FROM invoice WHERE firm_id = ?", (firm_id,)).fetchone()
    return f"INV-{row['n'] + 1:05d}"


def create_invoice(conn, firm_id, matter_id, issued_on=None):
    entries = conn.execute(
        "SELECT id, hours, rate FROM time_entry"
        " WHERE firm_id = ? AND matter_id = ? AND invoice_id IS NULL",
        (firm_id, matter_id),
    ).fetchall()
    if not entries:
        raise ValueError("nothing to bill")

    subtotal = sum(
        (
            Decimal(str(e["hours"])) * Decimal(str(e["rate"]))
            for e in entries
        ),
        Decimal("0"),
    )
    subtotal = round_cents(subtotal)
    tax = round_cents(subtotal * Decimal(str(TAX_RATE)))
    total = round_cents(subtotal + tax)

    issued_on = issued_on or date.today().isoformat()
    cur = conn.execute(
        "INSERT INTO invoice (firm_id, matter_id, number, issued_on, subtotal, tax, total)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            firm_id,
            matter_id,
            next_invoice_number(conn, firm_id),
            issued_on,
            float(subtotal),
            float(tax),
            float(total),
        ),
    )
    invoice_id = cur.lastrowid
    conn.executemany(
        "UPDATE time_entry SET invoice_id = ? WHERE id = ?",
        [(invoice_id, e["id"]) for e in entries],
    )
    conn.commit()
    return get_invoice(conn, firm_id, invoice_id)


def get_invoice(conn, firm_id, invoice_id):
    row = conn.execute(
        "SELECT * FROM invoice WHERE id = ? AND firm_id = ?", (invoice_id, firm_id)
    ).fetchone()
    return dict(row) if row else None
