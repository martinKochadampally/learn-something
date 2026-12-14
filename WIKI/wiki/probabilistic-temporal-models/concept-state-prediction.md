---
type: "Study Concept"
title: "Prediction"
description: "Computing the posterior over a future state by applying the transition model recursively without new evidence."
x-study-page-id: "concept-state-prediction"
---

# Prediction

Prediction computes the posterior distribution over a future state given all evidence to date, for example the probability of rain three days from now.[^1]

Prediction is essentially filtering without the addition of new evidence: at every time step only prediction is performed and no update occurs, applying the transition model recursively.[^2]

The more uncertainty there is, the shorter the mixing time, and the more the future is obscured.[^3]

## Related pages

- [Recursive Filtering](concept-recursive-filtering.md)
- [Smoothing](concept-smoothing.md)

[^1]: [28. filtering.pptx, slide 3](../../raw/563a8ca188ef73d63f05cd0bc676410538580df7567b0a46ff691ddbbba4b4f7.pptx#slide=3)
[^2]: [28. filtering.pptx, slide 12](../../raw/563a8ca188ef73d63f05cd0bc676410538580df7567b0a46ff691ddbbba4b4f7.pptx#slide=12)
[^3]: [28. filtering.pptx, slide 13](../../raw/563a8ca188ef73d63f05cd0bc676410538580df7567b0a46ff691ddbbba4b4f7.pptx#slide=13)
