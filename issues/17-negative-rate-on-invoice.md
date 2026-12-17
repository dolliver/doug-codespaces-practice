# Invoice shows a negative line for a lawyer's time

**Labels:** bug, billing, validation
**Reported by:** Support

A firm set a special rate for one lawyer on a matter and typed `-250` by mistake.
Ledgerly accepted it. The next invoice had a negative line and the total was
lower than the client's agreed fee. Nobody noticed until the client paid.

The user's default rate screen rejects negative numbers, so the firm assumed
the matter rate screen would too.
