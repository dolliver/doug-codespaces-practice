# Security: a user could open a document from another firm

**Labels:** bug, security, P0
**Reported by:** Security team (bug bounty report)

A researcher with a trial account changed the number in `GET /documents/{id}` and
got back the metadata (file name, size, matter id) of a document that belongs to a
different firm. File names often include client names, so this is a confidentiality breach.

Please fix, and tell us whether any other endpoint has the same problem.
