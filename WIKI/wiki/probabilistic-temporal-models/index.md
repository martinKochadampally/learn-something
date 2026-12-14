# Probabilistic-Temporal-Models

- [Gibbs Sampling](concept-gibbs-sampling.md) - A Markov chain Monte Carlo method that randomly walks along the Markov chain induced by a Bayes net to estimate a posterior distribution.
- [Hidden Markov Model](concept-hidden-markov-model.md) - A temporal probabilistic model in which state variable values are the possible states of the world and evidence variables may be discrete or continuous.
- [HMM Robot Localization](concept-hmm-robot-localization.md) - Applying HMM filtering, smoothing and Viterbi analysis to locate a robot moving among obstacles with noisy NESW sensors.
- [Kalman Filter](concept-kalman-filter.md) - A recursive state estimator for noisy continuous systems whose estimate confidence improves as variance decreases.
- [Matrix Formulation of Filtering](concept-matrix-filtering.md) - Rewriting the pointwise products of the filtering recursion as matrix products involving the transition and observation matrices.
- [Matrix Formulation of Smoothing](concept-matrix-smoothing.md) - Writing the smoothing recursion in matrix form, with improvements allowing smoothing in constant space.
- [Most Likely Explanation](concept-most-likely-explanation.md) - Finding the most probable sequence of states to have generated a given sequence of observations.
- [Prediction](concept-state-prediction.md) - Computing the posterior over a future state by applying the transition model recursively without new evidence.
- [Recursive Filtering](concept-recursive-filtering.md) - Maintaining and updating a posterior state estimate on the fly through prediction and evidence update, without revisiting the full history.
- [Sensor Model](concept-sensor-model.md) - The observation model relating evidence variables to hidden states, expressible as a diagonal observation matrix under independent sensor errors.
- [Smoothing](concept-smoothing.md) - Computing the posterior distribution over a past state given all evidence to date.
- [Stationary Distribution](concept-stationary-distribution.md) - The probability inflow of each state equaling its outflow, found by solving a reduced linear system or given by Gibbs sampling's target posterior.
- [Transition Model](concept-transition-model.md) - The model specifying how the state of the world evolves over time, used by prediction in an HMM.
