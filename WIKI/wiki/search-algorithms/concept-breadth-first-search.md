---
type: "Study Concept"
title: "Breadth-First Search"
description: "Expanding the root first, then all successors level by level using a FIFO queue."
x-study-page-id: "concept-breadth-first-search"
---

# Breadth-First Search

BFS expands the root first, then all its successors, next their successors, and so on, making it a systematic search.[^1]

BFS is complete even when the state space is infinite and always finds a solution with a minimum number of actions.[^1]

When no solution exists, BFS cannot detect it: in an infinite state space it will execute forever without telling that no solution exists.[^2]

The BFS algorithm uses a FIFO queue and adopts early goal test, testing as soon as a node is generated.[^3]

## Related pages

- [Best-First Search](concept-best-first-search.md)
- [Depth-First Search](concept-depth-first-search.md)
- [Iterative Deepening Search](concept-iterative-deepening-search.md)

[^1]: [4. uninformed search.pptx, slide 11](../../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=11)
[^2]: [4. uninformed search.pptx (notes), slide 11](../../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=11)
[^3]: [4. uninformed search.pptx, slide 12](../../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=12)
