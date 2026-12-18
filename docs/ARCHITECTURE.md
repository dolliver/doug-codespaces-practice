# Architecture

## Layers

1. **API** (`app/api/`). One router per area. Routers do no business logic:
   they take the `CurrentUser` and a `Session` from dependencies, call a
   service and return a schema from `app/schemas/`.
2. **Services** (`app/services/`). One module per domain. A service function
   checks permissions, applies rules, writes an audit event and commits.
   Services raise errors from `app/core/errors.py`; the API turns them into
   JSON (`{"error": {"code", "message"}}`).
3. **Repositories** (`app/repositories/`). Query helpers. `FirmRepository`
   scopes every query to one firm.
4. **Models** (`app/models/`). SQLAlchemy 2.0 declarative models. Tenant
   tables use `FirmScopedMixin` (adds `firm_id`).

Pure logic that does not need the database lives in `app/rules/` (deadlines)
and `app/i18n/` (formatting).

## Multi-tenancy

A firm is a tenant. Every tenant table has `firm_id`. The gateway sets
`X-Firm-Id`; `app/core/auth.py` resolves it into a `CurrentUser`.
Rule: never load a tenant row by id alone; go through a repository or filter
on `firm_id`.

## Permissions

Roles: `owner`, `lawyer`, `staff` (`app/models/user.py`).

- `require_role(current, ...)` guards sensitive actions (issuing invoices,
  trust withdrawals, audit export).
- Matter access: owners see all matters. Others see a matter unless they are
  on its block list, or it is `restricted` and they are neither on the allow
  list nor the responsible lawyer. See `app/core/permissions.py`.

## Billing flow

```
time entries + expenses (unbilled)
        |  POST /matters/{id}/invoices
        v
   draft invoice (lines copied from sources)
        |  POST /invoices/{id}/issue  -> number, due date, sources marked billed,
        v                               first reminder job queued
     issued --payments--> partially_paid --> paid
        |
        +--> void (owner only; releases sources)
```

Rates: a matter-specific rate (`matter_rate`) wins over the user's default.
Tax: a single sales tax rate from settings.

## Trust ledger

`trust_transaction` is append-only. Balance = deposits - withdrawals - transfers.
Transfers move money from a client's trust balance to pay that client's invoice.

## Deadlines

`app/rules/` holds holidays per jurisdiction and rules such as `RESPONSE`
(10 court days after service) or `PRETRIAL-BRIEF` (14 court days before a
hearing). Creating a hearing creates its deadlines
(`deadline_service.deadlines_for_new_event`).

## Background jobs

`job` table + `app/jobs/worker.py`. Handlers register with `@handler("kind")`
in `app/jobs/handlers.py`. Failed jobs retry with backoff up to
`job_max_attempts`. A worker claims a job (`queued` -> `running`) before running it; a job still
`running` after `job_running_timeout_minutes` is put back in the queue. Current jobs: `invoice_reminder`, `recalculate_deadlines`.
Reminders are written to the `notification` outbox; a separate mailer sends them.

## Migrations

`migrations/versions/NNNN_*.py`, applied by `python -m app.core.migrate`.

## Not here (by design)

Real authentication, file storage (only metadata), the mailer, the PDF service.
