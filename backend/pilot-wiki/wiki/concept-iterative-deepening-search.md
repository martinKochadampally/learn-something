---
type: "Study Concept"
title: "Iterative Deepening Search"
description: "Repeated depth-limited search combining DFS memory benefits with BFS-like completeness."
x-study-page-id: "concept-iterative-deepening-search"
---

# Iterative Deepening Search

Iterative deepening combines the benefits of DFS and BFS by repeatedly running depth-limited search, which returns a goal state if found or failure once all nodes are exhausted and no solution exists at any node.[^1][^2][^3]

When the goal is at depth d, nodes at the bottom level are generated once and next-to-bottom nodes twice; when no goal exists in a finite state space, IDS behaves like BFS.[^4]

## Related pages

- [Uninformed Search (COMS 4720/5720 lecture)](source-ed94e73dd67480b31f2e83d6.md)
- [Depth-First Search](concept-depth-first-search.md)
- [Breadth-First Search](concept-breadth-first-search.md)

[^1]: [4. uninformed search.pptx, slide 23](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=23)
[^2]: [4. uninformed search.pptx, slide 24](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=24)
[^3]: [4. uninformed search.pptx, slide 22](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=22)
[^4]: [4. uninformed search.pptx, slide 25](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=25)
