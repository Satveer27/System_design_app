# Design decisions

Choices made while building, kept for interviews. Each is marked **Trade-off** (real alternatives,
something given up) or **No trade-off** (one clear or required option). See `CLAUDE.md`.

## #24 Fixtures API: difficulty grid and gameweek fixtures

### Missing gameweek returns 404 (Trade-off)
- **Options:** return `404 {"detail": "Gameweek not found"}`, or return `200` with empty data.
- **Chosen:** 404 for `GET /api/fixtures` when the requested gameweek, or the next gameweek, is not
  stored.
- **Given up:** the frontend must handle an error before the first sync instead of drawing an empty page.
- **Why:** an empty `200` cannot be told apart from a gameweek that really has no fixtures.

### Grid with an unstored `from_gameweek` returns an empty 200 (Trade-off)
- **Options:** check `from_gameweek` against stored gameweeks and return 404, or build the cells without
  checking.
- **Chosen:** no check. An unsynced database gives a grid of empty cells.
- **Given up:** the two endpoints answer differently for the same case, and the grid cannot say "not synced".
- **Why:** it saves a query, and an empty grid is acceptable before the first sync.

### Difficulty is FPL's own value, not calculated (Trade-off)
- **Options:** copy `team_h_difficulty` and `team_a_difficulty` from FPL's fixtures, or calculate our own
  rating from form and results.
- **Chosen:** copy FPL's values; each club gets its own side's value.
- **Given up:** control over how difficulty is defined.
- **Why:** it matches what FPL managers already see, and needs no model.

### `data_updated_at` is nullable (Trade-off)
- **Options:** `str` as the contract says, or `datetime | None`.
- **Chosen:** `datetime | None`, null only when no fixtures are stored, the same as the players API.
- **Given up:** the generated frontend type is `string | null`, so it must handle null.
- **Why:** a strict `str` would need a made-up timestamp or an error for an empty table.

### Grid stops at gameweek 38 (No trade-off)
`from_gameweek` and `count` are each limited to 1–38 by the contract, and the grid is cut at 38 so a
request such as `from_gameweek=37&count=5` returns gameweeks 37 and 38.

### One cell per club per gameweek (No trade-off)
Required by the contract: a blank gameweek is an empty cell and a double is two fixtures in one cell.

## #14 Pre-deadline snapshot of FPL's expected points

### Hourly check that acts once (Trade-off)
- **Options:** a DAG scheduled at a time computed from the deadline, or a fixed hourly DAG that reads the
  next deadline from the database and acts when it is within an hour.
- **Chosen:** hourly DAG. It acts on the first run within an hour of the deadline and skips when the
  gameweek already has rows.
- **Given up:** the snapshot may be taken up to an hour before the deadline rather than at an exact moment.
- **Why:** deadlines move, and the schedule never needs changing.

### Missed snapshot alert comes from the same job (No trade-off)
A deadline that passed in the last hour with no rows sends a Discord alert, so each missed deadline alerts once.

### Snapshot rows are never updated (No trade-off)
The primary key is (gameweek, player) and the insert does nothing on conflict, so a rerun keeps the first values.
The gameweek comes first because the job and phase 2 read by gameweek.

### Clubs and players are loaded from the fresh response (Trade-off)
- **Options:** skip players not yet stored, or upsert clubs and players from the same response first.
- **Chosen:** upsert them first, reusing the daily sync's `upsert`.
- **Given up:** this job now writes to `clubs` and `players`; only the daily sync marks unlisted players unavailable.
- **Why:** the snapshot cannot be redone after the deadline, and FPL adds players around deadlines.

### Retries instead of a longer lead time (Trade-off)
- **Options:** retry the task twice, five minutes apart, or take the snapshot earlier than one hour before.
- **Chosen:** retries.
- **Given up:** a failure that outlasts the retries still loses the gameweek, alerted after the deadline.
- **Why:** an earlier snapshot is further from the deadline, so its expected points are staler.

### Gameweek must match FPL's `is_next` (No trade-off)
The expected points in the response belong to FPL's next gameweek. If it differs from the gameweek read from the database
(a deadline moved since the daily sync), the task fails and nothing is saved.


## #15 Gameweek results

### Stats are stored per started fixture, not once per gameweek (Trade-off)
- **Options:** act once after FPL marks the gameweek finished and data checked (the issue text), or every hour
  store the fixtures that have started until each is finished.
- **Chosen:** hourly, per fixture. A new `fixtures.stats_complete` flag stops a finished fixture being fetched again.
- **Given up:** stored numbers for an unfinished fixture can change on the next run, and the job needs a fresh
  `fixtures` response (one extra request) every hour.
- **Why:** waiting for the whole gameweek leaves results days old on the site. The gameweek to fetch comes from the
  started fixtures in our own table, so no schedule or `is_current` flag is needed.

### Double gameweek players come from `element-summary` (Trade-off)
- **Options:** leave the stats FPL only gives as gameweek totals empty for these rows, copy the totals onto both
  rows, or fetch `element-summary/{id}/` for the players of clubs with two fixtures.
- **Chosen:** `element-summary`, about 50 to 100 requests in a double gameweek and none otherwise. Those players'
  rows never use `live` stats, so a later `live` run cannot overwrite them.
- **Given up:** the "few requests per run" pipeline rule, which now has this one exception.
- **Why:** NULLs or doubled totals would leave the table less accurate than FPL's own app. A club with two fixtures
  is read from the fixtures table, so it is known before the second match is played.

### Double gameweek test data (No trade-off)
No real double gameweek exists yet. The test moves real fixture 12 into gameweek 1 in the fixtures response and uses
real `element-summary` responses for four players of the two clubs. Only the fixture's gameweek is changed.

### Upsert updates only the columns it is given (No trade-off)
`upsert` listed every non-key column in its update, which would reset `stats_complete` to false on each fixtures load.
It now updates the columns present in the rows.

### The fixture of a row comes from `explain`, not the player's club (No trade-off)
A player's current club is not the club they played for in an old gameweek, so a row placed by club lands on the wrong
fixture after a transfer. The fixture is taken from the fixtures the player is explained in. A player is sent to
`element-summary` when their club, or both clubs of their fixture if they have left it, has two fixtures in the gameweek.

### A fixture without a history row yet is skipped until finished (Trade-off)
- **Options:** fail the run when `element-summary` has no row for a started fixture, or skip it until the fixture finishes.
- **Chosen:** skip while unfinished, fail once finished.
- **Given up:** a lagging history row is stored on a later hourly run, not on the first.
- **Why:** failing every hour, with an alert each time, over a row FPL has not published yet.

### A live player who is not stored is skipped, not a failure (Trade-off)
- **Options:** fail the run until the daily sync stores the player, or skip the player.
- **Chosen:** skip. The rest of the gameweek is stored, and no fixture of that run is flagged complete, so the next hourly
  run after the daily sync stores the missing rows.
- **Given up:** until the sync runs, finished fixtures are fetched again every hour and the skipped player's rows are late.
- **Why:** failing blocked every other player's results, for up to a day, because FPL added one player.

### Double gameweek detection and the row's fixture (Trade-off)
- **Options:** read the double gameweek from the live `explain` list, from the stored fixtures, or from the player's club.
- **Chosen:** a club with two fixtures in the gameweek is read from the stored fixtures, refreshed every run, so it is known
  before the second match is played. The row's fixture comes from the player's `explain`.
- **Given up:** a player who left a club is checked against both clubs of their fixture, so some opposition players get an
  extra `element-summary` request.
- **Why:** the fixtures table lists both matches before the second is played, and the current club is wrong after a transfer.

### No column recording where a row came from (No trade-off)
Which source a player's rows come from follows from the fixtures table on every run, and a double gameweek player never
reads `live` stats, so a tag column adds nothing the rules do not already guarantee.

### `post_gameweek` and `daily_sync` share the fixtures refresh (Trade-off)
- **Options:** `post_gameweek` reads the fixtures `daily_sync` stored, or fetches and loads them itself each run.
- **Chosen:** it fetches and loads them each run with the same code, so scores and the `started` and `finished` flags are
  current within the hour.
- **Given up:** one extra request an hour, and two jobs write the same table.
- **Why:** the flags up to a day old would delay stored results by up to a day. The two jobs otherwise differ:
  `daily_sync` stores clubs, gameweeks and players with season totals (aggregated over the season, not per gameweek),
  and `post_gameweek` stores each player's stats per fixture.

## #14 addendum: where the deadline comes from

### The deadline is read from the stored gameweeks (Trade-off)
- **Options:** read `deadline_time` from the `gameweeks` table, loaded once a day by `daily_sync`, or refresh the
  gameweeks from FPL on every hourly run. Only the first is built.
- **Chosen:** the stored deadline. `pre_deadline` fetches a fresh player list only when it takes the snapshot, and it does
  not update the `gameweeks` table.
- **Given up:** the deadline can be up to a day old. If FPL moves a deadline earlier after the last sync, the job can run
  after the real deadline and miss the snapshot. The job checks that FPL's next gameweek matches the stored one, so a
  snapshot taken after the deadline fails and saves nothing.
- **Why:** deadlines move rarely, and refreshing them every hour costs a request an hour for a few moves a season.

### How a missed snapshot is alerted (No trade-off)
Two things alert Discord. A deadline that passed in the last hour with no snapshot rows sends a message from the job. A task
that raises, for example the gameweek mismatch check when FPL's next gameweek differs from the stored one, alerts through
the failure callback. The first check also uses the stored deadline, so it can stay quiet when a deadline was moved
earlier. This is from reading the code; the moved deadline case has not been run.
