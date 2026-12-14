---
type: "Study Concept"
title: "Gibbs Sampling"
description: "A Markov chain Monte Carlo method that randomly walks along the Markov chain induced by a Bayes net to estimate a posterior distribution."
x-study-page-id: "concept-gibbs-sampling"
---

# Gibbs Sampling

Gibbs sampling is essentially a random walk along the induced Markov chain, with each step resampling a nonevidence variable conditioned on the Markov blanket.[^1]

The stationary distribution of the Gibbs sampling process is exactly the posterior distribution for the nonevidence variables conditioned on the evidence.[^2]

The transition kernel that defines the Gibbs sampling Markov chain can be specified explicitly, which underlies the proof of its correctness.[^3][^4][^5][^6]

On the car insurance network, Gibbs sampling is expected to outperform likelihood weighting when the evidence is downstream in the Bayes net.[^7]

## Related pages

- [Stationary Distribution](concept-stationary-distribution.md)

[^1]: [26. Markov chains.pptx, slide 3](../../raw/5cb6a70ea1c586a2a1ebd01c6617a16ba8b29f78f6c060bf86200b02e8b32fc6.pptx#slide=3)
[^2]: [26. Markov chains.pptx, slide 4](../../raw/5cb6a70ea1c586a2a1ebd01c6617a16ba8b29f78f6c060bf86200b02e8b32fc6.pptx#slide=4)
[^3]: [26. Markov chains.pptx, slide 5](../../raw/5cb6a70ea1c586a2a1ebd01c6617a16ba8b29f78f6c060bf86200b02e8b32fc6.pptx#slide=5)
[^4]: [26. Markov chains.pptx, slide 6](../../raw/5cb6a70ea1c586a2a1ebd01c6617a16ba8b29f78f6c060bf86200b02e8b32fc6.pptx#slide=6)
[^5]: [26. Markov chains.pptx, slide 7](../../raw/5cb6a70ea1c586a2a1ebd01c6617a16ba8b29f78f6c060bf86200b02e8b32fc6.pptx#slide=7)
[^6]: [26. Markov chains.pptx, slide 8](../../raw/5cb6a70ea1c586a2a1ebd01c6617a16ba8b29f78f6c060bf86200b02e8b32fc6.pptx#slide=8)
[^7]: [26. Markov chains.pptx, slide 11](../../raw/5cb6a70ea1c586a2a1ebd01c6617a16ba8b29f78f6c060bf86200b02e8b32fc6.pptx#slide=11)
