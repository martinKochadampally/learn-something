---
type: "Study Concept"
title: "Minimum-Remaining-Values (MRV) Heuristic"
description: "Choosing the variable with the fewest legal values left, with the degree heuristic as tie-breaker."
x-study-page-id: "concept-mrv-heuristic"
---

# Minimum-Remaining-Values (MRV) Heuristic

The minimum-remaining-values (MRV) heuristic chooses the variable with the fewest legal values, also called the most-constrained-variable or fail-first heuristic; if some variable has no legal values left, it is selected, and MRV performs better than random or static orderings.[^1]

The degree heuristic is used as a tie-breaker for MRV or at the start of search, since choosing a variable order is not solved by any single optimal rule.[^2][^1]

Variable ordering follows fail-first (fewer successful assignments to backtrack over), while value ordering follows fail-last, since only one solution is needed and it makes sense to try the most likely values first; the least-constraining-value heuristic chooses the value ruling out the fewest choices for neighbors, creating maximum room for later assignments.[^3][^4]

Combining MRV with forward checking makes search more effective, and the combination can solve the 1000-queen problem.[^5]

## Related pages

- [Backtracking Search](concept-backtracking-search.md)
- [Forward Checking](concept-forward-checking.md)

[^1]: [16. backtracking & local search.pptx, slide 7](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=7)
[^2]: [16. backtracking & local search.pptx, slide 6](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=6)
[^3]: [16. backtracking & local search.pptx, slide 8](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=8)
[^4]: [16. backtracking & local search.pptx, slide 9](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=9)
[^5]: [16. backtracking & local search.pptx, slide 12](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=12)
