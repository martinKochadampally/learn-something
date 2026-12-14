---
type: "Study Concept"
title: "Backtracking Search"
description: "Extending partial CSP assignments to full solutions through recursive depth-limited variable assignment."
x-study-page-id: "concept-backtracking-search"
---

# Backtracking Search

Constraint propagation often ends with partial solutions, and backtracking search extends them to full solutions by solving a CSP with depth-limited search in which any value can be assigned to any variable at depth 1.[^1]

CSP assignments are commutative, so the order of applying a given set of actions does not matter and only a single variable need be considered at each node; at the root one chooses between assigning one variable or another, not between orders of assignment.[^2]

The backtracking algorithm tries to extend a partial assignment into a solution via a recursive call in which another unassigned variable is considered, typically after inference steps such as arc- or path-consistency or forward checking that return reduced domains.[^3][^4]

## Related pages

- [Depth-Limited Search](../search-algorithms/concept-depth-limited-search.md)
- [Forward Checking](concept-forward-checking.md)
- [Minimum-Remaining-Values (MRV) Heuristic](concept-mrv-heuristic.md)

[^1]: [16. backtracking & local search.pptx, slide 2](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=2)
[^2]: [16. backtracking & local search.pptx, slide 3](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=3)
[^3]: [16. backtracking & local search.pptx, slide 4](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=4)
[^4]: [16. backtracking & local search.pptx, slide 5](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=5)
