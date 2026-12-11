---
type: "Study Concept"
title: "Depth-First Search"
description: "Expands the deepest frontier node first; small frontier but non-optimal and possibly incomplete."
x-study-page-id: "concept-depth-first-search"
---

# Depth-First Search

Depth-first search expands the deepest node in the frontier first, which keeps the frontier small and avoids a reached-node table, but returns the first solution found even if it is not cheapest.[^1][^2][^3]

DFS may expand the same state many times via different paths, can get stuck in an infinite loop in a cyclic state space unless nodes are checked for cycles, and can go down an infinite path forever, making it incomplete.[^4][^5][^6]

## Related pages

- [Uninformed Search (COMS 4720/5720 lecture)](source-ed94e73dd67480b31f2e83d6.md)
- [Best-First Search](concept-best-first-search.md)
- [Iterative Deepening Search](concept-iterative-deepening-search.md)

[^1]: [4. uninformed search.pptx, slide 17](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=17)
[^2]: [4. uninformed search.pptx, slide 21](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=21)
[^3]: [4. uninformed search.pptx, slide 18](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=18)
[^4]: [4. uninformed search.pptx, slide 19](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=19)
[^5]: [4. uninformed search.pptx (notes), slide 19](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=19)
[^6]: [4. uninformed search.pptx, slide 20](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=20)
