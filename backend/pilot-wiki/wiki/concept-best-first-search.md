---
type: "Study Concept"
title: "Best-First Search"
description: "Frontier-based node expansion with a structured node record, implementable as BFS or DFS by queue discipline."
x-study-page-id: "concept-best-first-search"
---

# Best-First Search

Best-first search expands a frontier node, returns it if its state is a goal, and otherwise generates child nodes and adds them to the frontier; nodes record STATE, PARENT, ACTION, and PATH-COST.[^1]

The same best-first algorithm implements breadth-first search with a FIFO queue and depth-first search with a LIFO queue, while a priority queue pops the node with minimum cost.[^2][^3][^4][^5]

## Related pages

- [Uninformed Search (COMS 4720/5720 lecture)](source-ed94e73dd67480b31f2e83d6.md)
- [Tree Search](concept-tree-search.md)
- [Breadth-First Search](concept-breadth-first-search.md)
- [Depth-First Search](concept-depth-first-search.md)
- [Uniform-Cost Search](concept-uniform-cost-search.md)

[^1]: [4. uninformed search.pptx, slide 4](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=4)
[^2]: [4. uninformed search.pptx (notes), slide 4](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=4)
[^3]: [4. uninformed search.pptx, slide 5](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=5)
[^4]: [4. uninformed search.pptx, slide 6](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=6)
[^5]: [4. uninformed search.pptx (notes), slide 6](../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=6)
