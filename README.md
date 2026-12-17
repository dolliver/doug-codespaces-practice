# Ledgerly

Practice management API for small law firms: matters, clients, time entries,
invoices, trust (client money) ledger, court deadlines and documents.

Every record belongs to a firm. Callers identify their firm with the
`X-Firm-Id` header (stand-in for real auth).

## Setup

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m app.seed          # creates ledgerly.db with two demo firms
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs for the API.

## Tests

```bash
pytest -q
```

## Layout

- `app/main.py` – HTTP routes
- `app/db.py` – SQLite schema and connection
- `app/billing.py` – time entries and invoices
- `app/trust.py` – trust ledger
- `app/deadlines.py` – court deadline calculator
- `app/formatting.py` – date and money display
- `app/seed.py` – demo data
- `issues/` – open issues from product and support
