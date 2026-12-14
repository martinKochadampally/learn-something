---
type: "Study Concept"
title: "Local Search for CSPs"
description: "Complete-assignment search that changes one variable value at a time, guided by the min-conflicts heuristic."
x-study-page-id: "concept-local-search-csp"
---

# Local Search for CSPs

In local search for CSPs every state corresponds to a complete assignment and search changes the value of one variable at a time.[^1]

The min-conflicts heuristic starts with a complete assignment, randomly chooses a conflicted variable, and selects the value that results in the least conflicts with other variables; it has been applied to problems such as the 8-queen puzzle.[^1][^2][^3]

Min-conflicts is also effective on hard problems such as observation scheduling for the Hubble Space Telescope, and local search is applicable online, for example repairing an airline's weekly schedule in the advent of bad weather.[^4]

## Related pages

- [Backtracking Search](concept-backtracking-search.md)

[^1]: [16. backtracking & local search.pptx, slide 13](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=13)
[^2]: [16. backtracking & local search.pptx, slide 14](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=14)
[^3]: [16. backtracking & local search.pptx, slide 15](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=15)
[^4]: [16. backtracking & local search.pptx, slide 16](../../raw/f0fe0d2e0d16935a639b7b33a68ac92469f90bd2ae69bcce5f58ed7c9d15d997.pptx#slide=16)
