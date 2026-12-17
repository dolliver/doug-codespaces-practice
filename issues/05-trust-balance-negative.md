# Client trust balance went negative

**Labels:** bug, trust-accounting, compliance, P0
**Reported by:** Compliance

During a trust reconciliation, Harper & Cole found that client Jordan Reyes has a
trust balance of **-$300**. Jordan never deposited money. Someone recorded a
withdrawal for Jordan and the system accepted it because Acme Corp had money in trust.

Bar rules say money held for one client must never pay for another client.
A client's trust balance must never go below zero. The firm also reports
two staff once withdrew at the same time and both went through.
