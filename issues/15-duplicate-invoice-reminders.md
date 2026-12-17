# Clients receive the same overdue reminder two or three times

**Labels:** bug, jobs, notifications, customer-reported
**Reported by:** Support

Since we scaled the job worker to 3 replicas last week, several clients got the
same "invoice is overdue" email two or three times within a minute. One client
complained to the firm that it looked like harassment.

With a single worker it seemed fine. We want to keep 3 replicas for throughput.
