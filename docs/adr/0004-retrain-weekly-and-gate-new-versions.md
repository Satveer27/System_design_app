---
status: accepted
---

# Retrain every gameweek and test only new model versions

The model is trained again as soon as every fixture of a gameweek is finished, and the next gameweek is predicted straight away. A weekly training run replaces the last one if its predictions pass basic checks. Only a new model version, with other features, settings or model type, has to beat the current one: CI compares both walk-forward over 2025-26 and the season so far. This replaces two consequences of ADR 0002: predictions made an hour before the deadline, and retrained models replacing the current one only if they score better.

## Considered Options

- **Every weekly retrain must score better**: one gameweek is too noisy to judge one extra week of data.
- **Predict an hour before the deadline**: has the latest injury news, but managers see predictions too late to plan with them.
- **Deploy a model file trained on a computer**: nobody else can check how it was made.

## Consequences

- Predictions can be days old at the deadline. A player FPL rules out is shown as 0 and the teams are picked again, but the model is not run again.
- Live accuracy may be lower than the backtest, which used injury news from closer to the deadline.
