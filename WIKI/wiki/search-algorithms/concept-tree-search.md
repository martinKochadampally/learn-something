---
type: "Study Concept"
title: "Tree Search"
description: "Superimposing a search tree over the state space graph to find a path from the initial state to a goal state."
x-study-page-id: "concept-tree-search"
---

# Tree Search

Tree search superimposes a search tree over the state space graph to find a path from the initial state to the goal state, with the core question being which frontier node to expand next.[^1]

Search nodes carry STATE, PARENT, ACTION (applied at the parent to generate the node), and PATH-COST (total cost from the initial state to the node).[^2]

Search proceeds by returning a popped node if its state is a goal state, and otherwise generating child nodes and adding them to the frontier.[^2]

The frontier is managed as a queue supporting IS-EMPTY, POP, TOP, and ADD operations.[^3]

## Related pages

- [Best-First Search](concept-best-first-search.md)
- [Uninformed Search](concept-uninformed-search.md)

[^1]: [4. uninformed search.pptx, slide 3](../../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=3)
[^2]: [4. uninformed search.pptx, slide 4](../../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=4)
[^3]: [4. uninformed search.pptx, slide 5](../../raw/72c7defd0d824fdf113193ef799f29e619772564cea509cabcad24808c2bba86.pptx#slide=5)
