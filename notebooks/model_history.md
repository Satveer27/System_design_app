# Model history

What each version of the points model scored and what changed. Newest first. Every figure comes from
running `predictions_walkthrough.ipynb`, except those marked "separate script".

## How a version is scored

- **Walk-forward:** every gameweek is predicted by a model trained only on earlier fixtures, then its results join the training data and the model is trained again.
- **2025-26 (gameweeks 2 to 38) is for choosing** features and models. Its scores are slightly flattering.
- **2026-27 (gameweeks 2 to 15) is the test.** No feature or model was chosen on it. Once a later version is chosen after looking at these gameweeks, only newer gameweeks count as a clean test.
- **Main figure:** RMSE in points, for players who played.
- **Compared with:** FPL's own expected points (`ep_next`, saved before the gameweek), and each player's average over his last 5 fixtures.

## Version 1, 2026-12-19

Eight Poisson regressions (goals, assists, saves, bonus, defensive contribution, cards, 60 minutes, and goals conceded per club), turned into points with FPL's scoring rules. A player is expected to play if he played his last fixture and FPL has not ruled him out.

### Points

| Season | Forecast | RMSE | MSE | MAE |
|---|---|---|---|---|
| 2025-26 | Version 1 | 2.978 | 8.868 | 2.146 |
| 2025-26 | FPL | 3.300 | 10.889 | 2.313 |
| 2025-26 | Last 5 | 3.208 | 10.293 | 2.230 |
| 2026-27 | Version 1 | 2.926 | 8.559 | 2.121 |
| 2026-27 | FPL | 3.268 | 10.682 | 2.260 |
| 2026-27 | Last 5 | 3.135 | 9.830 | 2.179 |

Lower RMSE than FPL in 36 of 37 gameweeks of 2025-26 and 14 of 14 of 2026-27.

### Teams picked by the solver

Average real points per gameweek. Best Squad counts the 11 who start, with the captain doubled and no substitutions.

| Team | Season | Version 1 | FPL | Last 5 | Best possible |
|---|---|---|---|---|---|
| Team of the week | 2025-26 | 53.4 | 48.9 | 42.3 | 137.6 |
| Team of the week | 2026-27 | 54.6 | 47.6 | 48.9 | 134.3 |
| Best Squad | 2025-26 | 62.4 | 52.9 | 47.4 | 154.6 |
| Best Squad | 2026-27 | 59.9 | 52.4 | 50.1 | 151.3 |

Best Squad beat FPL's by 9.0 points a gameweek over both seasons (95% interval 4.9 to 12.8, 51 gameweeks, separate script). On 2026-27 alone the interval is -0.6 to 15.6: 14 gameweeks are too few to be sure.

### Feature ablation on points

Each row adds one group of columns to every stat model.

| Features | RMSE 2025-26 | RMSE 2026-27 | Below FPL, 2026-27 |
|---|---|---|---|
| FPL's own forecast | 3.300 | 3.268 | |
| Last 5 average | 3.208 | 3.135 | 4.1% |
| Position only, with the playing rule and FPL's scoring rules | 3.084 | 3.029 | 7.3% |
| + his own recent numbers | 3.019 | 2.965 | 9.3% |
| + playing time | 3.006 | 2.949 | 9.8% |
| + fixture (club model, home or away) | 2.978 | 2.929 | 10.4% |
| + opponent form and head-to-head | 2.978 | 2.926 | 10.5% |

### Tried and dropped

| Idea | Result on 2025-26 |
|---|---|
| Boosted trees, random forest | linear was best or within 0.6% of the best on every stat |
| Classifier for who plays (logistic regression) | right 85.7% of the time, the rule 88.6% |
| Classifier in front of the goals model | worse |
| Price as a feature | added nothing |
| End-of-season difficulty ratings | removed: FPL changes them during the season, so they leaked the future |

### Known weak spots

- A player who missed his last fixture gets 0, so returning players and new signings are missed.
- Players expected to play do so 86% of the time, but get full playing points.
- Penalty takers are not marked.
