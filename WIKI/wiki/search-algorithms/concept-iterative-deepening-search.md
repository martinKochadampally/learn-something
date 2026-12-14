---
type: "Study Concept"
title: "Iterative Deepening Search"
description: "A search that combines the benefits of DFS and BFS by repeatedly running depth-limited searches."
x-study-page-id: "concept-iterative-deepening-search"
---

# Iterative Deepening Search

Iterative deepening search combines the benefits of DFS and BFS.[^1]

Depth-limited search, stepped through by IDS, returns a goal state if found and failure if it has exhausted all nodes and is certain no solution exists.[^2]

When the goal is found at depth d, bottom-level nodes are generated once and next-to-bottom-level nodes twice; when no goal exists in a finite state space, time and memory behavior is the same as BFS.[^3]

## Related pages

- [Depth-Limited Search](concept-depth-limited-search.md)
- [Depth-First Search](concept-depth-first-search.md)
- [Breadth-First Search](concept-breadth-first-search.md)

[^1]: [4. uninformed search.pptx, slide 23](../../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=23)
[^2]: [4. uninformed search.pptx, slide 24](../../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=24)
[^3]: [4. uninformed search.pptx, slide 25](../../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=25)
