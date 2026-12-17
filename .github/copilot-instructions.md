# Ledgerly project instructions

## Project overview

- Ledgerly is a Python 3.11 FastAPI practice-management API backed by SQLite.
- The API uses `X-Firm-Id` as a stand-in for authentication. Every request is
  scoped to the firm identified by that header.
- `app/main.py` owns HTTP routes and request/response models.
- `app/billing.py`, `app/trust.py`, `app/deadlines.py`, and
  `app/formatting.py` own domain behavior.
- `app/db.py` owns the SQLite schema and connection setup.
- `tests/` contains pytest tests; `tests/conftest.py` provides an in-memory
  database and FastAPI `TestClient`.

## Tenant isolation

- Treat firm isolation as a security requirement. Every read or write of firm
  data must include `firm_id` in the query or domain call.
- Validate related records within the requesting firm. For example, a matter,
  client, user, invoice, or document belonging to another firm must not be
  accessible or modifiable.
- Preserve the API's not-found behavior for cross-firm resources: return a
  404 rather than revealing that a resource exists.
- When changing an endpoint, inspect analogous endpoints for the same
  tenant-isolation bug. Add a focused cross-firm regression test.

## Development workflow

- Use the repository virtual environment when available:
  `.venv/bin/python` and `.venv/bin/pytest`.
- Install dependencies with `pip install -r requirements.txt`.
- Run the full test suite with `pytest -q`.
- Run a focused test file with `pytest -q tests/<file>.py`.
- Use `python -m app.seed` only when a demo `ledgerly.db` is needed.
- Start the API with `uvicorn app.main:app --reload`.

## Code and test conventions

- Keep changes small and follow the existing module boundaries.
- Put HTTP concerns in `app/main.py`; put reusable business rules in the
  corresponding domain module.
- Keep Pydantic request models in `app/main.py` and use existing exception
  handling patterns (`HTTPException`, `ValueError`, and domain exceptions).
- Use parameterized SQLite queries. Never interpolate request values into SQL.
- Reuse `tests/conftest.py` fixtures for API tests. Use the in-memory database
  fixture and `headers(firm_id)` helper.
- Add or update tests for behavior changes, especially tenant boundaries,
  status codes, and error behavior.
- Do not edit or commit `ledgerly.db`, `.venv/`, `.pytest_cache/`, or generated
  coverage files.

## Issue workflow

- `issues/` contains product and support issue briefs. Read the relevant brief
  before changing code and implement its acceptance criteria.
- Do not edit issue briefs unless the user explicitly asks.
- For bug fixes, verify the reported case and audit similar code paths before
  concluding that the bug is isolated.
