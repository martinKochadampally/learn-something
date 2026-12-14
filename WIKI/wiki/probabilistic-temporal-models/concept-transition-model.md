---
type: "Study Concept"
title: "Transition Model"
description: "The model specifying how the state of the world evolves over time, used by prediction in an HMM."
x-study-page-id: "concept-transition-model"
---

# Transition Model

The hidden Markov model specifies a transition model, and multiple variables in the model can be combined into a vector seen as a single variable.[^1]

In the robot localization formulation, the transition model assumes a uniform distribution of the robot's starting location, with the distribution nonzero only for the 42 valid starting squares, and the robot is equally likely to move to any adjacent square.[^2][^3]

## Related pages

- [Hidden Markov Model](concept-hidden-markov-model.md)
- [Sensor Model](concept-sensor-model.md)

[^1]: [30. hidden Markov models.pptx, slide 2](../../raw/eb98b35156c8e18e4454b968d661888563b4ed3524d0e2ee2e54de14a355010f.pptx#slide=2)
[^2]: [30. hidden Markov models.pptx, slide 9](../../raw/eb98b35156c8e18e4454b968d661888563b4ed3524d0e2ee2e54de14a355010f.pptx#slide=9)
[^3]: [30. hidden Markov models.pptx, slide 8](../../raw/eb98b35156c8e18e4454b968d661888563b4ed3524d0e2ee2e54de14a355010f.pptx#slide=8)
