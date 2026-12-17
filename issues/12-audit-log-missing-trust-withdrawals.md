# Compliance export is missing trust withdrawals

**Labels:** bug, trust-accounting, compliance, audit
**Reported by:** Compliance

During a bar audit, Harper & Cole exported the audit trail (`GET /audit/export.csv`).
It lists trust deposits and transfers to invoices, but no withdrawals at all, even
though the client ledger shows several. The auditor asked who approved each
withdrawal and we could not answer from the audit trail.

Every movement of client money must be in the audit trail with who did it and when.
