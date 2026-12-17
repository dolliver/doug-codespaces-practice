# Matters list takes 8+ seconds for larger firms

**Labels:** bug, performance
**Reported by:** SRE

p95 latency for `GET /matters` is 8.4 s for firms with more than 1,500 matters,
when `page_size=100`. Small firms are fine. Database CPU spikes when these firms
open the matters screen. The slow-query log shows no single slow query, just a very
large number of small ones per request.
