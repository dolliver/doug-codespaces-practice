# Feature: conflict check before opening a matter

**Labels:** feature, compliance, matters
**Requested by:** PM (top request from Irish and Spanish pilot firms)

Before a firm takes a new matter, it must check that it does not already act for,
or against, any of the people involved. Today we only store the client, so firms
check by hand in spreadsheets.

What we need:
- Record the other parties on a matter (opposing party, related companies, witnesses).
- A conflict search across clients and parties, tolerant to small spelling
  differences and accents ("Lucía Pérez" vs "Lucia Perez"), and company suffixes
  ("Ltd", "S.L.", "LLC").
- Show hits with the matter, the role, and whether the matter is open.
- Record who ran the check and the result, for the audit trail.
- Walled matters (see the ethical wall issue) must still count as a conflict, but
  without revealing details to users who are blocked.
