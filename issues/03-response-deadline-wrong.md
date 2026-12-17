# Response deadline is a day early, and ignores Christmas

**Labels:** bug, deadlines, high-risk
**Reported by:** Product (from a litigation customer)

A paralegal checked our calculator by hand. Papers served on Friday 18 Dec 2026,
10 court days to respond. They count Mon 21, Tue 22, Wed 23, Thu 24, (25 is a
holiday), Mon 28, Tue 29, Wed 30, Thu 31, (1 Jan holiday), Mon 4, Tue 5 Jan.
So the deadline is **Tuesday 5 January 2027**.

`GET /deadlines/response?served_on=2026-12-18&days=10` gives a different date.
Missing a court deadline is a malpractice risk for our customers, so this is urgent.
