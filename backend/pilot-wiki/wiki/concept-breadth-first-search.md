---
type: "Study Concept"
title: "Breadth-First Search"
description: "Systematic level-by-level expansion that finds minimum-action solutions but with large space cost."
x-study-page-id: "concept-breadth-first-search"
---

# Breadth-First Search

Breadth-first search expands the root, then all its successors, then their successors, making it systematic, complete even on infinite state spaces, and guaranteed to find a solution with a minimum number of actions.[^1]

BFS uses a FIFO queue with early goal testing, and its time and space complexities grow with branching factor; the lecture also notes that if no solution exists, BFS cannot detect it and will run forever on an infinite space.[^2][^3][^4]

## Related pages

- [Uninformed Search (COMS 4720/5720 lecture)](source-ed94e73dd67480b31f2e83d6.md)
- [Best-First Search](concept-best-first-search.md)

[^1]: [4. uninformed search.pptx, slide 11](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=11)
[^2]: [4. uninformed search.pptx, slide 12](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=12)
[^3]: [4. uninformed search.pptx, slide 13](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=13)
[^4]: [4. uninformed search.pptx (notes), slide 11](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=11)
