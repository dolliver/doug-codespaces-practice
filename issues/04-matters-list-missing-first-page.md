# Matters list skips the first matters

**Labels:** bug, api
**Reported by:** Support

A firm with 25 matters says their oldest matters never show up in the list.
Our mobile app calls `GET /matters?page=1&page_size=20` and then `page=2`.
Page 1 starts at matter 21, and page 2 is empty. Their integration partner also
asked whether the list stays stable when matters are added while they page through.
