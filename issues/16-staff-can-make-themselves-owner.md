# Staff user promoted themselves to owner

**Labels:** bug, security, permissions, P0
**Reported by:** Security team

An internal pen-test found that a user with the `staff` role can call
`PATCH /users/{their own id}` with `{"role": "owner"}` and it succeeds. After that
they could export the audit log and withdraw trust money. They could also change
other users' hourly rates.

Creating users is correctly limited to owners, so we expected this to be too.
