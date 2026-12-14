---
type: "Study Concept"
title: "Forward Checking"
description: "Inference that reduces neighboring variable domains after each new assignment during backtracking."
x-study-page-id: "concept-forward-checking"
---

# Forward Checking

Forward checking is an inference step in which every new variable assignment opens the door for new domain reductions on neighboring variables.[^1]

In backtracking with forward checking, assigning a color deletes that color from the domains of adjacent unassigned variables; a variable left with a single value is then forced, and an empty domain signals that the assignment fails.[^2]

Search becomes more effective when forward checking is combined with MRV, and the combination can solve the 1000-queen problem.[^3]

## Related pages

- [Backtracking Search](concept-backtracking-search.md)
- [Minimum-Remaining-Values (MRV) Heuristic](concept-mrv-heuristic.md)

[^1]: [16. backtracking & local search.pptx, slide 10](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=10)
[^2]: [16. backtracking & local search.pptx, slide 11](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=11)
[^3]: [16. backtracking & local search.pptx, slide 12](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=12)
