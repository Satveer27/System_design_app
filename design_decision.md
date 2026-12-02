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

### A live player who is not stored fails the run (Trade-off)
- **Options:** skip players missing from `players`, or fail until the daily sync stores them.
- **Chosen:** fail.
- **Given up:** results for the whole gameweek can wait up to a day after FPL adds a player.
- **Why:** a skipped player's row is lost for good once the fixture is flagged complete.
