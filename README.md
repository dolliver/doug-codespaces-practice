# Ledgerly

Practice management API for small law firms: clients, matters, time and
expenses, invoices and payments, the trust (client money) ledger, court
calendars and deadlines, documents, and an audit trail.

Ledgerly is live in the US and piloting in Ireland. Spain is next.

## Quick start

```bash
python3.11 -m venv .venv && source .venv/bin/activate
make install
make seed        # fresh ledgerly.db with three demo firms (US, IE, ES)
make run         # http://localhost:8000/docs
make test
```

In Codespaces the dev container installs dependencies and seeds the database
for you. Run `make run` and open the forwarded port.

Every request needs an `X-Firm-Id` header. Add `X-User-Id` to act as a
specific user; without it you act as the firm's owner.

```bash
curl -H 'X-Firm-Id: 1' localhost:8000/matters/1
curl -H 'X-Firm-Id: 1' -H 'X-User-Id: 4' localhost:8000/matters/1   # as staff
```

Demo data: firm 1 Harper & Cole LLP (US; users 1 owner, 2 lawyer, 4 staff),
firm 2 Byrne Solicitors (IE; user 3), firm 3 Ruiz Abogados (ES; user 5).

## Architecture in one minute

```
HTTP  ->  app/api/*          routers: parse, call a service, shape the response
          app/services/*     business rules, permissions, audit, commits
          app/repositories/* firm-scoped queries
          app/models/*       SQLAlchemy 2.0 tables
          app/rules/*        pure deadline logic (business days, holidays, rules)
          app/jobs/*         background jobs (job table + worker)
          app/i18n/*         messages and display formatting
          app/core/*         config, db, auth, permissions, errors, pagination
```

More detail in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
How to contribute: [CONTRIBUTING.md](CONTRIBUTING.md).
Open work: [issues/](issues/).

## Useful commands

| Command | What it does |
|---|---|
| `make run` | API with reload |
| `make worker` | process background jobs (reminders, deadline recalculation) |
| `make migrate` | apply migrations in `migrations/versions` |
| `make test` | run the test suite |
| `make lint` / `make fmt` | ruff |
