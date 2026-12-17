# Invoice totals are sometimes off by a cent

**Labels:** bug, billing, customer-reported
**Reported by:** Support (escalated from Harper & Cole LLP)

The firm's bookkeeper says invoice totals don't match their accounting system.
Example: two entries by Sam Cole (1.1 h and 0.3 h at $215.50). Our invoice shows a
tax of `24.89025` in the API and the PDF rounds it differently from QuickBooks.
They have had several invoices off by $0.01 this quarter, and the auditor flagged it.

Expected: subtotal 301.70, tax 24.89, total 326.59. Amounts should always be exact to the cent.
