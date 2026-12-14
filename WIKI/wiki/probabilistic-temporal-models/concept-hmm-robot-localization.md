---
type: "Study Concept"
title: "HMM Robot Localization"
description: "Applying HMM filtering, smoothing and Viterbi analysis to locate a robot moving among obstacles with noisy NESW sensors."
x-study-page-id: "concept-hmm-robot-localization"
---

# HMM Robot Localization

The localization task originally gave the robot a single Move action and a perfect sensor reporting whether obstacles are immediately to the north, east, south, and west; the HMM formulation makes it more realistic by allowing noise in sensing obstacles and by making the robot equally likely to move to any adjacent square.[^1][^2]

The robot can also use smoothing to work out where it was at a given past time; localization error is measured as the Manhattan distance from the true location, and under this setup the robot is lost.[^3]

The Viterbi path error is measured as the average Manhattan distance of states on the Viterbi path (the most likely explanation) from the corresponding states on the true path, and the robot is lost by this measure as well.[^4]

## Related pages

- [Hidden Markov Model](concept-hidden-markov-model.md)
- [Smoothing](concept-smoothing.md)
- [Most Likely Explanation](concept-most-likely-explanation.md)

[^1]: [30. hidden Markov models.pptx, slide 7](../../raw/eb98b35156c8e18e4454b968d661888563b4ed3524d0e2ee2e54de14a355010f.pptx#slide=7)
[^2]: [30. hidden Markov models.pptx, slide 8](../../raw/eb98b35156c8e18e4454b968d661888563b4ed3524d0e2ee2e54de14a355010f.pptx#slide=8)
[^3]: [30. hidden Markov models.pptx, slide 13](../../raw/eb98b35156c8e18e4454b968d661888563b4ed3524d0e2ee2e54de14a355010f.pptx#slide=13)
[^4]: [30. hidden Markov models.pptx, slide 14](../../raw/eb98b35156c8e18e4454b968d661888563b4ed3524d0e2ee2e54de14a355010f.pptx#slide=14)
