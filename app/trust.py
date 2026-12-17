from datetime import datetime, timezone


class InsufficientFunds(Exception):
    pass


def _now():
    return datetime.now(timezone.utc).isoformat()


def firm_trust_balance(conn, firm_id):
    row = conn.execute(
        "SELECT COALESCE(SUM(CASE WHEN kind = 'deposit' THEN amount ELSE -amount END), 0) AS bal"
        " FROM trust_transaction WHERE firm_id = ?",
        (firm_id,),
    ).fetchone()
    return row["bal"]


def client_trust_balance(conn, firm_id, client_id):
    row = conn.execute(
        "SELECT COALESCE(SUM(CASE WHEN kind = 'deposit' THEN amount ELSE -amount END), 0) AS bal"
        " FROM trust_transaction WHERE firm_id = ? AND client_id = ?",
        (firm_id, client_id),
    ).fetchone()
    return row["bal"]


def deposit(conn, firm_id, client_id, amount, memo=""):
    if amount <= 0:
        raise ValueError("amount must be positive")
    conn.execute(
        "INSERT INTO trust_transaction (firm_id, client_id, kind, amount, memo, created_at)"
        " VALUES (?, ?, 'deposit', ?, ?, ?)",
        (firm_id, client_id, amount, memo, _now()),
    )
    conn.commit()
    return client_trust_balance(conn, firm_id, client_id)


def withdraw(conn, firm_id, client_id, amount, memo=""):
    if amount <= 0:
        raise ValueError("amount must be positive")
    committed = False
    try:
        conn.execute("BEGIN IMMEDIATE")
        if client_trust_balance(conn, firm_id, client_id) < amount:
            raise InsufficientFunds("not enough money in trust")
        conn.execute(
            "INSERT INTO trust_transaction (firm_id, client_id, kind, amount, memo, created_at)"
            " VALUES (?, ?, 'withdrawal', ?, ?, ?)",
            (firm_id, client_id, amount, memo, _now()),
        )
        bal = client_trust_balance(conn, firm_id, client_id)
        conn.commit()
        committed = True
        return bal
    finally:
        if not committed:
            conn.rollback()
