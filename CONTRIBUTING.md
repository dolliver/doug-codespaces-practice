# Contributing

## Setup

```bash
python3.11 -m venv .venv && source .venv/bin/activate
make install && make seed
```

## Workflow

1. One branch per issue: `fix/NN-short-name` or `feat/NN-short-name`.
2. Write or update a test that shows the problem first.
3. Keep changes small and in the right layer (see docs/ARCHITECTURE.md).
4. `make lint && make test` before pushing.
5. PR description: problem, root cause, change, tests, risks.

## Tests

- `tests/` mirrors `app/`: `tests/api`, `tests/services`, `tests/rules`, ...
- Fixtures in `tests/conftest.py`: `session` (in-memory SQLite with seed
  data), `client` (FastAPI TestClient), `query_counter`.
- Builders in `tests/factories.py`.
- Seed ids are named constants in `conftest.py` (`US_FIRM`, `SAM_LAWYER`, ...).

## Conventions

- Services commit; repositories never do.
- Every tenant query filters `firm_id`.
- Every change to money, access or client data writes an audit event.
- New tables go in a new migration file.
