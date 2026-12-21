# FPL Analytics

A free site where Fantasy Premier League managers see predicted points for every player, plan their team for the next gameweek and check how well the predictions did.

## The game

**Gameweek**:
One round of Premier League fixtures in the FPL season, numbered 1 to 38.
_Avoid_: Week, round, matchday

**Deadline**:
The time after which managers can no longer change their team for a gameweek.
_Avoid_: Cutoff, lock time

**Fixture**:
One Premier League match between two clubs in a gameweek.
_Avoid_: Game, match

**Club**:
A Premier League football club.
_Avoid_: Team

**Player**:
A footballer who can be picked in FPL, with a position, a club and a price.
_Avoid_: Footballer, element

**Manager**:
A person who plays FPL, identified by their FPL team ID.
_Avoid_: FPL user, entry

**Squad**:
The 15 players a manager owns, within the budget and at most three per club.
_Avoid_: Team, roster

**Purchase price**:
What a manager paid for a player in their squad.
_Avoid_: Buy price, cost price

**Selling price**:
What a manager gets for selling a player: the purchase price plus half of any rise, rounded down to £0.1m, or the price if it has not risen.
_Avoid_: Sell value, sale price

**Chip**:
A one-off boost a manager plays in a gameweek. A wildcard or a Free Hit makes every transfer of that gameweek free.
_Avoid_: Power-up, boost

## This site

**User**:
A person with an account on this site, who may link a manager's team ID.
_Avoid_: Account, member

**Prediction**:
The expected points for one player in one gameweek, fixed before the deadline.
_Avoid_: Projection, forecast, xP

**Baseline**:
FPL's own expected points for a player, used as the yardstick a prediction must beat.
_Avoid_: Benchmark, ep_next

**Plan**:
A user's saved squad for one gameweek, with starting 11 and captain, used to compare predicted scores before making changes in FPL.
_Avoid_: Draft, lineup, team

**Best Squad**:
The squad FPL's rules allow whose starting 11, with the captain counted twice, has the highest total prediction in a gameweek.
_Avoid_: Optimal team, dream team, model team

**Team of the Week**:
The 11 players with the highest total prediction in a valid formation, ignoring price and club limits.
_Avoid_: Best eleven, dream team

**Model Version**:
A set of features, settings and model type that makes predictions, numbered v1, v2 and so on. Training it again on newer fixtures does not change its number.
_Avoid_: Model, release, iteration

**Training Run**:
One training of a model version on every fixture played so far.
_Avoid_: Retrain, new version

**Tier List**:
A user's ranking of players into named tiers, which can be shared.
_Avoid_: Ranking, board

**Scorecard**:
The public comparison of predictions and the baseline with what players actually scored in a gameweek.
_Avoid_: Report, accuracy page, leaderboard

**Favourite**:
A player or club a user has bookmarked to follow.
_Avoid_: Bookmark, watchlist, follow
