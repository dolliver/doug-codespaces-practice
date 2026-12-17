import os
import sqlite3

DB_PATH = os.environ.get("LEDGERLY_DB", "ledgerly.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS firm (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    country TEXT NOT NULL DEFAULT 'US',
    locale TEXT NOT NULL DEFAULT 'en_US'
);
CREATE TABLE IF NOT EXISTS user (
    id INTEGER PRIMARY KEY,
    firm_id INTEGER NOT NULL REFERENCES firm(id),
    name TEXT NOT NULL,
    hourly_rate REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS client (
    id INTEGER PRIMARY KEY,
    firm_id INTEGER NOT NULL REFERENCES firm(id),
    name TEXT NOT NULL,
    email TEXT
);
CREATE TABLE IF NOT EXISTS matter (
    id INTEGER PRIMARY KEY,
    firm_id INTEGER NOT NULL REFERENCES firm(id),
    client_id INTEGER NOT NULL REFERENCES client(id),
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    opened_on TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS time_entry (
    id INTEGER PRIMARY KEY,
    firm_id INTEGER NOT NULL REFERENCES firm(id),
    matter_id INTEGER NOT NULL REFERENCES matter(id),
    user_id INTEGER NOT NULL REFERENCES user(id),
    worked_on TEXT NOT NULL,
    hours REAL NOT NULL,
    rate REAL NOT NULL,
    description TEXT,
    invoice_id INTEGER REFERENCES invoice(id)
);
CREATE TABLE IF NOT EXISTS invoice (
    id INTEGER PRIMARY KEY,
    firm_id INTEGER NOT NULL REFERENCES firm(id),
    matter_id INTEGER NOT NULL REFERENCES matter(id),
    number TEXT NOT NULL,
    issued_on TEXT NOT NULL,
    subtotal REAL NOT NULL,
    tax REAL NOT NULL,
    total REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS trust_transaction (
    id INTEGER PRIMARY KEY,
    firm_id INTEGER NOT NULL REFERENCES firm(id),
    client_id INTEGER NOT NULL REFERENCES client(id),
    kind TEXT NOT NULL CHECK (kind IN ('deposit', 'withdrawal')),
    amount REAL NOT NULL,
    memo TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS document (
    id INTEGER PRIMARY KEY,
    firm_id INTEGER NOT NULL REFERENCES firm(id),
    matter_id INTEGER NOT NULL REFERENCES matter(id),
    filename TEXT NOT NULL,
    content_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    uploaded_at TEXT NOT NULL
);
"""


def connect(path: str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(path or DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()
