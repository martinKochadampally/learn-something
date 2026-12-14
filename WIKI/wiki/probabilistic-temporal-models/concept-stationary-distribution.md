---
type: "Study Concept"
title: "Stationary Distribution"
description: "The probability inflow of each state equaling its outflow, found by solving a reduced linear system or given by Gibbs sampling's target posterior."
x-study-page-id: "concept-stationary-distribution"
---

# Stationary Distribution

For a small state space such as the sprinkler network, the stationary distribution can be found by requiring that each state's probability outflow equals its probability inflow, then solving the resulting linear system after removing one redundant equation because the system must be in exactly one of its states.[^1]

Solving the linear system directly is only possible when the state space is small.[^1]

Once the stationary distribution is known, it can be used to answer a query under the given evidence.[^2]

## Related pages

- [Gibbs Sampling](concept-gibbs-sampling.md)

[^1]: [26. Markov chains.pptx, slide 9](../../raw/5cb6a70ea1c586a2a1ebd01c6617a16ba8b29f78f6c060bf86200b02e8b32fc6.pptx#slide=9)
[^2]: [26. Markov chains.pptx, slide 10](../../raw/5cb6a70ea1c586a2a1ebd01c6617a16ba8b29f78f6c060bf86200b02e8b32fc6.pptx#slide=10)
