---
type: "Study Concept"
title: "Depth-First Search"
description: "Expanding the deepest node in the frontier first, with trade-offs in optimality, efficiency, and completeness."
x-study-page-id: "concept-depth-first-search"
---

# Depth-First Search

DFS expands the deepest node in the frontier first.[^1]

DFS is not optimal: it returns the first solution it finds, even if that solution is not the cheapest.[^2]

DFS may expand the same state many times via different paths and may get stuck in an infinite loop in a cyclic state space, so each node should be checked for cycles.[^3][^4]

DFS can be incomplete because it can go down an infinite path forever.[^5]

DFS remains attractive because it needs no table of reached nodes and keeps a small frontier.[^6]

## Related pages

- [Best-First Search](concept-best-first-search.md)
- [Depth-Limited Search](concept-depth-limited-search.md)
- [Iterative Deepening Search](concept-iterative-deepening-search.md)

[^1]: [4. uninformed search.pptx, slide 17](../../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=17)
[^2]: [4. uninformed search.pptx, slide 18](../../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=18)
[^3]: [4. uninformed search.pptx, slide 19](../../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=19)
[^4]: [4. uninformed search.pptx (notes), slide 19](../../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=19)
[^5]: [4. uninformed search.pptx, slide 20](../../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=20)
[^6]: [4. uninformed search.pptx, slide 21](../../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=21)
