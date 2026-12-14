---
type: "Study Concept"
title: "Recursive Filtering"
description: "Maintaining and updating a posterior state estimate on the fly through prediction and evidence update, without revisiting the full history."
x-study-page-id: "concept-recursive-filtering"
---

# Recursive Filtering

Filtering computes the posterior distribution over the current state given all evidence to date, for example the probability of rain today given all umbrella observations made so far; prediction instead computes the posterior over a future state, such as rain three days from now.[^1]

To be efficient enough for real-time use, a filtering algorithm maintains the current state estimate and updates it on the fly rather than going back over the entire history, i.e. it performs recursive estimation consisting of a prediction step, an update step, and a normalizing constant.[^2]

The update step incorporates the sensor model to turn the prior estimate into the posterior estimate, normalized by a constant.[^3][^4]

The prediction step is computed from the transition model, which is a first-order Markov process.[^4]

State tracking via this recursion is described as a 'forward' message that begins from an initial prior estimate.[^5]

In the umbrella world example, no observation is made on day 0; on day 1, upon the umbrella appearing, the algorithm first computes a prior estimate by prediction and then updates with the observation, and the same prediction-then-update cycle continues on day 2.[^6][^7]

## Related pages

- [Prediction](concept-state-prediction.md)
- [Smoothing](concept-smoothing.md)
- [Most Likely Explanation](concept-most-likely-explanation.md)

[^1]: [28. filtering.pptx, slide 3](../../raw/563a8ca188ef73d63f05cd0bc676410538580df7567b0a46ff691ddbbba4b4f7.pptx#slide=3)
[^2]: [28. filtering.pptx, slide 5](../../raw/563a8ca188ef73d63f05cd0bc676410538580df7567b0a46ff691ddbbba4b4f7.pptx#slide=5)
[^3]: [28. filtering.pptx, slide 6](../../raw/563a8ca188ef73d63f05cd0bc676410538580df7567b0a46ff691ddbbba4b4f7.pptx#slide=6)
[^4]: [28. filtering.pptx, slide 7](../../raw/563a8ca188ef73d63f05cd0bc676410538580df7567b0a46ff691ddbbba4b4f7.pptx#slide=7)
[^5]: [28. filtering.pptx, slide 8](../../raw/563a8ca188ef73d63f05cd0bc676410538580df7567b0a46ff691ddbbba4b4f7.pptx#slide=8)
[^6]: [28. filtering.pptx, slide 9](../../raw/563a8ca188ef73d63f05cd0bc676410538580df7567b0a46ff691ddbbba4b4f7.pptx#slide=9)
[^7]: [28. filtering.pptx, slide 10](../../raw/563a8ca188ef73d63f05cd0bc676410538580df7567b0a46ff691ddbbba4b4f7.pptx#slide=10)
