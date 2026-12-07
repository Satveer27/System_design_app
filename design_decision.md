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

### The deadline is refreshed from FPL every hour (Trade-off)
- **Options:** read `deadline_time` from the `gameweeks` table, loaded once a day by `daily_sync`, or fetch the player
  list on every hourly run and refresh the gameweeks from it before reading the deadline.
- **Chosen:** fetch every hour. The response is saved to S3 and the gameweeks are upserted, so a deadline FPL moved is
  used within the hour. The snapshot reuses that response and makes no second request.
- **Given up:** 24 requests a day instead of at most one per gameweek, and 24 saved copies of the player list a day.
  Sat chose this after the stored deadline was found to be up to a day old.
- **Why:** a deadline moved earlier after the daily sync could pass before the job acted, and the snapshot cannot be
  taken after the deadline.

### How a missed snapshot is alerted (No trade-off)
Two things alert Discord. A deadline that passed in the last hour with no snapshot rows sends a message from the job, now
using the refreshed deadline. A task that raises, for example the gameweek mismatch check, alerts through the failure
callback. This is from reading the code.

## #15 addendum: requests after a 429

### A 429 fails the task and nothing remembers it (Trade-off)
- **Options:** a shared pause (a row in the database, checked before every request), a pause held in memory, or none.
  The shared pause was built first and removed at Sat's request.
- **Chosen:** none. A 429 raises the existing request error, which stops the run, so the rest of an `element-summary`
  loop is not sent. Airflow retries the task twice, five minutes apart, and alerts only if the third try also fails. A 429
  that clears before then sends no alert.
- **Given up:** the next hourly run asks FPL again even if the 429 carried a longer `Retry-After`. The two hourly jobs
  (`pre_deadline` and `post_gameweek`) can run at the same time, so a 429 in one does not stop the other. The delay between
  `element-summary` requests is 0.5 seconds.
- **Why:** a pause held in memory is lost between task processes, and a database pause only matters when `Retry-After` is
  longer than the hour to the next run. Sat asked for no pause.

## #15 addendum: price in the snapshot

### The price is stored with the expected points, in this migration (No trade-off)
Sat asked for each player price to be saved at the same time as the expected points, so the site can graph price per gameweek.
`expected_points_snapshots.price` (£m) is filled from the same player list response, with no extra request. The column is
added in this issue migration, not nullable, because no rows exist yet. Past gameweeks have no price.

## #36 Plans API: storage and squad rules

### Squad rules are checked when a Plan is read, using that gameweek's prices (Trade-off)
- **Options:** store a `valid` flag and the problems when saving; run the pure rules on every read with current
  `players.price`; or run them on every read with the price saved in `expected_points_snapshots` for the Plan's gameweek.
- **Chosen:** run on every read, taking each player's price from the snapshot for the Plan's gameweek, and from
  `players.price` when that gameweek has no snapshot yet (a future gameweek).
- **Given up:** a little work per read (at most five Plans per user per gameweek), and one extra query per list. Plans
  for gameweeks saved before snapshots stored a price (no past rows) fall back to the current price.
- **Why:** current prices made an old Plan turn invalid when a player's price rose later. A stored result would also go
  stale. Changed after review at Sat's request.
- **Also from the snapshot:** club and position, saved by the pre-deadline job in the same row (`club_id`, `position`, added
  in this issue migration and backfilled from `players`). A player moving club later does not change the club limit of an
  old Plan.
- **Not checked:** injuries, suspensions and players leaving are not squad rules, so they never make a Plan invalid. A
  player missing from FPL's list is marked unavailable, never deleted.

### Plan players are rows in `plan_players` (Trade-off)
- **Options:** a JSON column on the Plan, or one row per player with foreign keys to `players`.
- **Chosen:** rows, with the primary key `(plan_id, player_id)`, which also stops a player appearing twice.
- **Given up:** replacing the squad on a save rewrites up to 15 rows.
- **Why:** the database refuses players that do not exist and deleting a user or Plan removes its rows.

### The five-Plan limit is counted in the service (Trade-off)
- **Options:** count the user's Plans before the insert, or lock the user row (`SELECT ... FOR UPDATE`) first, or keep a
  counter column with a constraint.
- **Chosen:** count before the insert.
- **Given up:** two simultaneous creates could both pass and leave six Plans.
- **Why:** a user creating Plans in parallel is unlikely, and the lock or counter adds a query or a column to every create.

### Expected points total uses the gameweek's snapshot (No trade-off)
`expected_points` from the Plan gameweek's snapshot is used when it exists, else `players.fpl_expected_points_next`.

## #40 Tier lists API with share links

### Tiers are rows in `tiers` and `tier_players` (Trade-off)
- **Options:** a JSON column holding the tiers, or a `tiers` table and a `tier_players` table with a foreign key to `players`.
- **Chosen:** tables, with the primary key `(tier_id, player_id)` and a `position` column for the order.
- **Given up:** a save replaces every tier row, so tier ids change on each PUT.
- **Why:** the database refuses players that do not exist and deleting a user or tier list removes its rows, as for Plans.

### The share token is a nullable unique column on the tier list (Trade-off)
- **Options:** a column on the tier list, or a separate `tier_list_shares` table.
- **Chosen:** `share_token`, null when not shared, made with `secrets.token_urlsafe(32)`.
- **Given up:** the token is stored in plain text, so a database leak exposes the shared links. They are public by design.
- **Why:** turning sharing off sets the column to null, which invalidates the link. Sharing again makes a new token. Starting to
  share a tier list that is already shared keeps its token.

### `owner_username` can be null (No trade-off)
`users.username` is nullable, so the shared view returns `null` for an owner who has not chosen one.

### Tier lists are capped at twenty per user (Trade-off)
- **Options:** cap the number of tier lists and return them all, or leave them unlimited and paginate `GET /api/tier-lists`.
- **Chosen:** a cap of twenty, counted in the service before the insert, with a 409 like the Plans limit.
- **Given up:** a user who wants a twenty-first must delete one, and two simultaneous creates could both pass the count.
- **Why:** the list stays small (at most 20 tier lists of at most 1000 players), so the contract's `{"items": [...]}` needs no
  paging parameters. Twenty is my choice; the issue sets no number.

## #20 Players API: player detail and history

### Blank gameweeks in `upcoming` are empty entries (Trade-off)
- **Options:** list only the fixtures that exist, or list the next five gameweeks with an entry for each.
- **Chosen:** the next five gameweeks from the next one. A blank gameweek is one entry with only `gameweek` set; a double is two entries.
- **Given up:** a client cannot tell "fewer fixtures than five" from "blank gameweek" by length, and must read the null `opponent`.
- **Why:** the issue asks for blank gameweeks to be shown, which a list of existing fixtures cannot do. The range stops at gameweek 38, and `upcoming` is empty when no gameweek is marked next.

### One entry per fixture; matches not played are listed but never best or worst (No trade-off)
`gameweeks` has one entry per stored `player_fixture_stats` row, so a double gameweek gives two entries and a match with 0 minutes is listed (`minutes: 0` marks it). Sat decided that `best_match` and `worst_match` ignore 0-minute matches and are null for a player who never played. On equal points the later fixture wins. Season totals come from the player row, not summed from the entries.

### Opponent and home/away come from the player's current club (Trade-off)
- **Options:** derive them from the player's current `club_id`, or store the opponent and `was_home` on each stats row.
- **Chosen:** the current club, because storing them needs a migration this issue does not have.
- **Given up:** a player who changed club mid-season shows wrong opponents for fixtures with the old club.
- **Why:** Sat asked for a follow-up issue to store them per row.

## #23 Clubs API: league table with movement and form

### Table order, movement and no-data policy (No trade-off)
Clubs are ordered by points, goal difference, goals for, then club id. The table is as of the latest gameweek with a finished fixture; movement is previous position minus position, against the table built from finished fixtures of earlier gameweeks. With no earlier results `previous_position` is null and `movement` is 0. With no finished fixture the endpoint returns 404 "Gameweek not found". Form is the last five results, oldest first.

### Club expected goals sum player stats by the player's current club (Trade-off)
- **Options:** sum `player_fixture_stats.expected_goals` by the player's current `club_id`, or store the club on each stats row.
- **Chosen:** the current club, as in the player detail endpoint.
- **Given up:** a player who changed club mid-season has his old-club xG grouped under his new club. It is lost, or counted on the wrong side when the new club was that fixture's opponent.
- **Why:** storing the club per stats row needs a migration, which this issue does not have.

### Past tables come from an optional `gameweek` filter, not stored history (Trade-off)
- **Options:** store a standings row per club per gameweek, or build the table on request from the finished fixtures up to `?gameweek=N`.
- **Chosen:** the filter. The table is the same calculation with fewer fixtures, and `previous_position` and `movement` are measured against the table before the last gameweek counted.
- **Given up:** each request re-reads every finished fixture up to that gameweek instead of one stored row per club.
- **Why:** stored history would duplicate the fixtures table and need a migration. A gameweek after the latest finished one returns the latest finished table, and a gameweek before any finished fixture returns 404.

## #28 Insights API: performance against expectation

- **Minimum minutes: 90 over the window (trade-off).** Options: a share of the window's possible minutes, or one fixed floor. A fixed floor is simple and keeps one-match players with a lucky goal out of the lists, but it lets a player with a single full match through in a five-week window. Chose the fixed floor.
- **Window = the last N gameweeks flagged finished (no trade-off).** Taken from `gameweeks.finished`, so a window never includes a gameweek still being played.
- **Underrated and overrated players: price bands and the position average (trade-off).** Options: points per million, a fitted line of points against price per position, or comparing with a peer group. Points per million was rejected because one bar for all prices favours cheap players who simply play (the 2 points for 60 minutes are a large share of a low price). The fitted line was rejected because its rule is hard to explain on the site. Chose two peer comparisons per position: the median points of the player's £1.0m price band (needs 5 players), and the mean points of the position. The position lists rank by difference divided by price (underrated) and difference times price (overrated), so price counts the right way in each direction. Given up: the band edges are arbitrary (£5.9m and £6.0m are in different bands, while £6.0m and £6.9m share one) and bands with fewer than 5 players give no result. Ranking is per position because points differ by position, top 5 each.

## #29 Insights API: step-ups, cheap bench and injuries

- **Step-ups: one list for two metrics (trade-off).** Options: rank minutes and points rises together, or
  take the top five of each. Minutes (up to 90) and points are on different scales, so one
  ranking would be all minutes; chose the top five per metric, giving up a single overall order.
- **Step-up averages are per stored fixture row (trade-off).** Options: average per fixture row, or sum a
  double gameweek first and average per gameweek. Per row follows the stored data and keeps the
  query a single aggregation; it gives up a per-gameweek view, so a double-gameweek player's
  points average counts each fixture on its own. The recent average covers the last three
  finished gameweeks, the season average all finished gameweeks.
- **Injured list is capped at 20, most owned first (trade-off).** Options: return every
  doubtful, injured or suspended player (89 in the stored data) or cap it. Chose the cap so the response stays small;
  gives up the full list.
- **Status filters, Sat's decision (trade-off).** Cheap bench leaves out injured, suspended and unavailable
  players and keeps doubtful ones; injured leaves out players who left the league (status `u`/`n`).
  Options: follow the issue's "status not available" wording literally, or filter. Filtering gives
  up literal agreement with the issue, and a doubtful player can still miss out; it keeps players
  who cannot play out of both lists.
- **Step-ups use the same status rule (Sat's decision, trade-off).** Options: rank every player,
  or only available and doubtful ones. Filtering gives up players who are rising but currently
  cannot play; it keeps unplayable players out of a list meant for picks.

## #32 Accounts: email and password sign-up with email verification

- **Scope changed by the owner (decision):** the issue started as passwordless email-link sign-in. Sat changed it on the issue: accounts are email, username and password only; Google sign-in (merged by an earlier issue) and email sign-in links are removed; an account is created unverified and can sign in only after its emailed link confirms the address. `backend/CLAUDE.md` was updated to match; no ADR covered it. The frontend's Google button needs its own issue.
- **Unverified accounts (trade-off):** sign-up creates the user row at once with `email_verified = false` and the password hash, versus keeping the hash on the emailed token and creating the user only on click. Given up: unverified rows sit in the users table. Gained: resend works for as long as the account exists, not only for 15 minutes, and "unverified" is a plain column every flow can check.
- **Usernames (trade-off):** required at sign-up, 3 to 20 letters, digits or `_` (checked by the request schema), and unique ignoring case through a unique index on `lower(username)`, versus a case-sensitive unique column. Given up: "Sat" and "sat" cannot both exist. The name is stored as typed. Usernames are public: shared tier lists show them.
- **Removing Google sign-in (decision):** Sat found two ways to sign in confusing and removed Google. This issue's migration drops `users.google_account_id`; its downgrade adds the column back empty. A row created by Google before this change keeps its email, is backfilled as verified and has no password, so its owner gets in by setting one through password reset.
- **Existing address or username on sign-up (decision):** Sat chose a strict rule: sign-up for an address that already has an account, verified or not, returns 409 "An account with this email already exists", and a username taken in any case returns 409 "Username taken"; nothing changes. Given up: sign-up reveals whether an address or username is in use. Accepted risk (Sat, on the issue): someone can sign up with another person's address and never verify, so the owner gets 409; if the owner then verifies through resend, the account keeps the other person's password.
- **Emails only for real accounts (decision):** an email is sent only on sign-up, on resend to an existing unverified account, and on reset for a verified account. Nothing is sent to an address with no account, so sending cost is bounded by sign-ups.
- **Rate limits (trade-off):** sign-up has 10 requests a minute per IP, because it is the only request that creates the account an email goes to; a successful sign-up starts the address's 2-minute cooldown, which resend shares. Reset has its own 2-minute cooldown. Cooldowns are kept in Redis with the address hashed. Sign-in, resend, reset, reset confirm and password change have no IP limit (Sat's decision). Given up: the IP limit is a fixed window, so a burst can straddle two windows; a person who lost the email waits 2 minutes; nothing slows password guessing.
- **Cooldown order (no trade-off):** sign-up never checks the address cooldown: it checks the IP limit, then that the email and username are free, and only after creating the account starts the address's cooldown, so a 409 or an IP refusal sends nothing and starts nothing. Resend checks `return_to` first, then the cooldown; resend and reset check the cooldown before the account lookup, so an unknown address gets the same 202 and 429 as a known one.
- **Account lookup leaks (trade-off):** resend and reset return 202 whether or not the address has an account, and sign-in returns the same 401 for a wrong password, unknown email or no password (an unknown or password-less address is checked against an unused hash). Given up: sign-up's 409 shows an address has an account, and an unverified account with the right password gets 403 "Confirm your email address".
- **Claiming a token (trade-off):** one `UPDATE ... WHERE used_at IS NULL AND expires_at > now() RETURNING` marks the token used and reads it in one statement, so two simultaneous clicks cannot both succeed. A select-then-update would need a row lock. Given up: a used row stays until it expires and is cleaned up.
- **Token storage (no trade-off):** tokens are 256-bit random values, so a plain SHA-256 hash is enough; no salt or slow hash is needed.
- **Latest link wins (no trade-off):** a new token deletes the address's unused tokens of the same purpose, so only the most recent verification or reset link works.
- **Token purposes (no trade-off):** verification and reset tokens have separate purposes and each endpoint accepts only its own, so a reset link cannot verify or sign anyone in and a verification link cannot reset a password.
- **Sender (trade-off):** the Resend HTTP API through `httpx`, already a dependency, instead of SMTP. Given up: tied to one provider and its verified sending domain. The send runs in a FastAPI background task after the 202, so no queue or Celery is needed. Given up: a send that fails after the 202 is logged, not retried.
- **Link host (no trade-off):** the verification link is built from the configured `API_URL` and the reset link from `SITE_URL`, never the request's `Host` header, which a client controls.
- **Address check (no trade-off):** exactly one plain address is sent to or stored; anything else (lists, display names) still gets 202. For resend and reset the response does not differ from a real address; sign-up's 409 for a taken address already differs.
- **Password hashing (trade-off):** argon2id through `argon2-cffi` (new dependency, on PyPI, justified in the PR) versus `hashlib.scrypt` from the standard library. scrypt needs no dependency but means writing the storage format, salt and comparison ourselves. Given up: a dependency with a compiled part. Hashing runs in a thread so it does not block the event loop.
- **Password reset (trade-off):** a site page where the person types the new password, with its own token purpose and two endpoints, versus changing it only in settings. Given up: two more endpoints. Gained: a normal forgot-password flow.
- **Cleanup (trade-off):** expired tokens are deleted when a new token is created and by an hourly Airflow DAG (`clean_email_tokens`). Given up: a DAG and its tests to maintain, and the on-request delete stays as a second path.
- **Account deletion (no trade-off):** tokens are keyed by email, not user id, so no foreign key can cascade them. `delete_tokens_for_email` removes every token for an address and #33's `DELETE /api/me` has to call it.
- **Login CSRF (accepted):** the verify GET signs the browser into the token's account, as in every emailed-link design.
- **Gaps:** other sessions stay valid after a reset or password change, because Redis sessions cannot be listed per user today. Unverified accounts that are never verified are not deleted. `users.username` and `users.password_hash` stay nullable for rows created before this change.
- **Shared HTTP client (no trade-off):** the Resend sender uses one `httpx.AsyncClient` opened in the app's lifespan and closed on shutdown. Opening a client builds its TLS context synchronously, which blocked the event loop for a median 271.5 ms on every send (see `METRICS.md`); now that happens once at startup. The send itself is awaited network I/O in a FastAPI background task after the 202, so it does not block other requests and needs no queue or thread.
- **Validation errors (no trade-off):** 422 responses list each error's `loc`, `msg` and `type` only, so a bad password body is never echoed back in `input`.
- **Error codes (gap):** an unverified sign-in and a CSRF failure are both 403 and differ only in `detail`; a machine-readable `code` would change every error response, so it is left for a later issue.
- **Missing email settings (gap):** `RESEND_API_KEY` and `EMAIL_FROM` are read when a sign-up, resend or reset runs, so a server started without them returns 500 on those requests instead of failing at startup. Checking at startup would stop every slot whose `.env` leaves them empty from starting the API.
## #37 Plans API: squad import and transfers

- **Imported squad in its own tables (trade-off).** Options: copy the squad into each Plan, store it as a flagged Plan row, or keep one row per user and gameweek. Plans are edited, so a copy loses the squad transfers are counted against, and a flagged row needs edit, delete, list and limit exceptions. Chose `imported_squads` and `imported_squad_players`, unique per user and gameweek. Given up: two extra tables and a migration. Only one baseline per user and gameweek, from the user's own linked team ID.
- **Free transfers are typed in, not computed (trade-off, Sat's decision).** FPL's public API has no free-transfers count. Options: work it out from `entry/{id}/history` (1 a week, banked to 5, a hit resets it) or let the user set it. The calculation cannot be checked against FPL and chips would break it. Chose a stored value starting at 1 and a `PUT /api/me/fpl-squad`. Given up: an extra step for the user and a default that can be wrong until they set it.
- **Gameweek after the latest uses the latest picks (no trade-off).** FPL returns 404 for picks of a gameweek that has not started, so the squad is the picks of the team's `current_event`, stored under the requested gameweek.
- **Stored squad is never refreshed (trade-off).** The issue says stored and reused for the gameweek, so a second request does not call FPL. Given up: transfers made on FPL after the import are not seen.
- **Transfers count players not in the squad (no trade-off).** `count` is the Plan's players missing from the imported squad; cost is 4 points beyond the free ones. Chips are ignored as in v1.

- **Budget of a Plan in an imported gameweek: bank plus the imported players' prices from our data (trade-off, Sat's decision).** Options: keep the fixed £100m, use FPL's `value` plus bank, or use the bank plus the imported players' prices in our own tables. The fixed budget flagged team 1's real squad as over budget (-£1.7m). FPL's value is at selling prices on the import day while Plans are costed from our prices, so an unchanged squad showed £1.7m left against a real bank of £0.9m. Chose bank plus our prices for the imported players, worked out when a Plan is read (no extra column), so an unchanged squad shows exactly the bank and a swap changes the budget left by the price difference. It applies to every Plan of that user and gameweek; Plans without an import keep £100m. Given up: selling a player whose price rose is credited at the full current price, while FPL pays only part of the rise; fixing it needs each player's purchase price from the team's transfer history, which was not checked or built (not worth the extra FPL calls for v1).
- **Failed imports wait 10 seconds (trade-off, Sat's decision).** Options: no limit, a per-user cooldown after a failed import, or a general request rate limit. A failed import stores nothing, so each retry would call FPL again. Chose a Redis key per user that lasts 10 seconds after a failure and returns 429 meanwhile. Given up: a user who fixes the cause (such as the team ID) waits up to 10 seconds; it is not a general rate limit.
- **Clear errors for bad imports (no trade-off).** FPL answering 404 on `entry` is 409 "FPL has no team with the linked ID" and players missing from our data is 502 "our player data is out of date"; both used to say FPL was unreachable.

## #33 Accounts: username, FPL team ID and deletion

- **Unknown FPL team ID is a 422 (`UnknownFplTeamError`), separate from the squad import's 409
  `FplTeamNotFoundError`:** no trade-off. The API contract for `PATCH /api/me` requires 422.
- **Sessions of a user are tracked in a Redis set (trade-off):**
  - Option A: scan Redis for every session on deletion. Costs a scan of all sessions.
  - Option B (chosen): `user-sessions:{id}` holds the user's session IDs, added on sign-in and
    deleted with the sessions on account deletion.
  - Given up: one extra Redis write per sign-in; signed-out IDs stay in the set until it expires.
- **FPL team checks are limited to 5 a minute per user (trade-off):** `PATCH /api/me` calls FPL, so
  an unlimited loop would send FPL unlimited requests. Uses `count_request`; given up: a user
  correcting a team ID repeatedly may get 429.
- **No migration:** the unique index on `lower(username)` already exists (`c5d8e1f2a4b6`).
- **Google linking not built:** the issue says its criterion and contract are not yet written.

## #41 Favourites API

- **Two tables, composite primary keys (trade-off).** Options: one `favourites` table with a kind column and a polymorphic id, or `favourite_players` and `favourite_clubs`. A single table cannot have a foreign key to both players and clubs. Chose two tables keyed on `(user_id, player_id)` and `(user_id, club_id)`, so the key makes duplicates impossible and the foreign keys keep ids valid. Given up: two near-identical sets of service functions.
- **Idempotent add with `ON CONFLICT DO NOTHING` (no trade-off).** A second PUT inserts nothing and still returns 204; a DELETE of a non-favourite deletes zero rows and returns 204.
- **Unknown id checked before the write, on DELETE too (no trade-off).** The contract gives 404 for both methods, so the player or club row is looked up first.
- **`data_updated_at` in the list (no trade-off).** The issue's conventions put it on every list response, as on the Plans list; it is the latest player fetch time.

## #66 Index the players filter and sort columns

- **Sort indexes on `total_points`, `form` and `price` only (trade-off).** Options: no index (a sequential scan and sort, 0.5 to 0.9 ms at 675 rows), indexes on all 16 sort columns, or indexes on the three measured candidates. Each index was kept only because the plan switched from `Seq Scan` + `Sort` to an `Index Scan` and the median fell (see `METRICS.md`). Each index is `(column DESC NULLS LAST, id)` to match `sort_order`. Given up: slower writes on the daily player upsert, and the other sort columns still scan.
- **No index for `max_price` alone (no trade-off).** The price filter query is served by the sort index; not measured separately.

## #80 Store opponent and was_home on player_fixture_stats

- **Store `club_id`, `opponent_id` and `was_home` on each row (trade-off).** Options: keep deriving them from the fixture and the player's current club, or store them. Deriving is wrong for a player who changed club. Stored columns are right at the cost of three columns per row and a pipeline that must supply them.
- **Source of the values (trade-off).** A player whose club plays the one fixture gets them from the fixture, with no extra request. A player on a double gameweek, or whose current club is not in the fixture (moved club), gets them from `element-summary` history (`opponent_team`, `was_home`), because `live` does not carry the club. Given up: one more FPL request per moved player.
- **Migration backfill (trade-off).** Existing rows are filled from the fixture where the player's current club played it. Other rows are deleted and their fixtures set `stats_complete = false`, so the next post-gameweek run stores them again with correct values. Given up: those rows are briefly absent.

## #86 Pipeline: one hourly sync for players, prices, fixtures and expected points

- **One hourly job replaces `daily_sync` and `pre_deadline` (trade-off, Sat's decision).** Options: keep the daily sync and load players in the hourly `pre_deadline` run too, or one hourly job that loads everything. `pre_deadline` already fetched the player list every hour and loaded only gameweeks from it, so prices were up to a day old with the data in hand. Chose one job. Given up: 24 runs a day now write `clubs`, `players` and `fixtures`, and a player list rejected by a shape check stops every table for that hour, not only the snapshot.
- **The snapshot is a step of the hourly job, after the player load (trade-off).** Options: keep a separate `pre_deadline` DAG with its own request, or a step that reads the player list the same run saved. Chose the step: no second request, and the players a snapshot row points to are stored by the step before it, which replaces the upsert of clubs and players inside the snapshot (#14). The deadline is still refreshed from FPL every hour (#14 addendum). Given up: the snapshot now waits on the load steps before it; each is retried twice, five minutes apart, as before.
- **Fixtures are a separate branch of the job (trade-off).** Options: fetch and check fixtures before any table changes, as `daily_sync` did, or after clubs and gameweeks in a branch beside players and the snapshot. Chose the branch, so a fixtures failure cannot stop the snapshot, which cannot be retaken after the deadline. Given up: a run with broken fixtures still updates clubs, gameweeks and players; the `fixtures` table is unchanged.
- **`post_gameweek` reads the stored fixtures (trade-off, Sat's decision; replaces the #15 decision that it fetches them itself).** Options: keep its own hourly fixtures request (72 requests a day by the schedules), or read what the hourly job stored (48) and run after it. The #15 reason was that the stored flags were up to a day old; they are now refreshed every hour. Chose the stored fixtures with `post_gameweek` at ten past the hour. Given up: if the hourly job's fixtures branch fails or runs past ten minutes, results are stored an hour later; and the two jobs no longer start at the same minute (#15 addendum on 429s).


## #89 Plans API: selling prices, free transfers and chips for the imported FPL squad

- **Re-scoped from "read this gameweek's transfers" (no trade-off).** `entry/{id}/transfers/` shows nothing after the last deadline: 0 of 86 teams had a row for the upcoming gameweek a day before its deadline. The imported squad is the squad at the last deadline and a Plan is the squad wanted for the next one, so the difference already holds every transfer of the gameweek.
- **Purchase prices come from the transfers log (trade-off).** Options: keep valuing the squad at current prices (no new request, budget too high for any player who has risen), ask the user to type 15 prices, or read `element_in_cost` from the log. Chose the log. Checked on 66 live teams: the half-the-rise rule matches 305 of 306 sales whose price was known. Given up: two more FPL requests per import (`history`, `transfers`).
- **A player with no log row is priced at the team's first gameweek (trade-off, Sat's decision).** A team that started in gameweek 1 uses `players.start_price` (`now_cost - cost_change_start`, stored by the hourly sync). A team that started later uses that gameweek's snapshot price, and if none is stored the purchase price is unknown, the player is valued at the current price and the squad says `budget_exact: false`. The other option was one `element-summary` request per such player, up to 15 per import. Given up: an approximate budget for those teams.
- **A player of the imported squad costs his selling price in a Plan (no trade-off).** With the budget counted in selling prices, costing owned players at the current price would put an unchanged squad over budget by the half-rises FPL keeps.
- **Free transfers are worked out from `history`, and refresh works them out again (trade-off, Sat's decision).** Options: keep the default of 1 until the user types a number, or derive it. The rule (start at 1, `min(5, max(0, free - made) + 1)` each gameweek, unchanged by a wildcard or Free Hit gameweek) gives FPL's points cost in every gameweek of 66 teams. `PUT` still corrects it. Given up: a typed-in number is lost on refresh.
- **After a Free Hit the squad comes from the gameweek before (no trade-off).** FPL reverts the squad and the bank (17 of 17 Free Hit gameweeks checked). Free Hit gameweeks are read from `history`, so the right picks are requested first time, with no extra request.
- **Chip on the Plan is typed in, wildcard and Free Hit only (trade-off, Sat's decision).** A chip for the upcoming gameweek is not public before the deadline, so it cannot be read. Bench Boost and Triple Captain change expected points, not transfers or budget, and are left out. `chip` is optional in `PUT /api/plans/{id}` and defaults to none, so a client that does not send it still works.
- **Refresh is a separate `POST`, limited to one per user per 20 seconds (trade-off, Sat's decision).** Options: `GET` imports again once a newer deadline has passed, or a manual refresh with `source_gameweek` returned so the site can prompt. Chose manual: `GET` keeps never calling FPL for a stored squad. The cooldown is set before FPL is called, so a failure counts too. No cap across users. Given up: a stale squad stays until the user refreshes.
- **The migration deletes stored imported squads (trade-off).** Options: add `source_gameweek` as nullable, backfill it with a guess, or delete the rows. A stored squad is a copy of FPL data that the next `GET` imports again, now with purchase prices; a guessed source gameweek would be wrong for squads imported early. Given up: free transfers typed in before the migration, and the downgrade does not bring the rows back.
- **A refresh of a squad from the latest deadline does not call FPL (trade-off, Sat's decision).** Picks, history and the transfers log only change at a deadline, so a second import between deadlines returns the same data. `imported_squads.deadline_gameweek` stores the latest gameweek FPL had for the team at import; refresh returns the stored squad when that is not behind the stored current gameweek. `source_gameweek` cannot be used for this, because after a Free Hit it is a gameweek earlier. Given up: refresh no longer works free transfers out again between deadlines (`PUT` corrects them), and for up to an hour after a deadline, until the hourly sync stores the new current gameweek, a refresh returns the old squad.
- **One cap on squad imports across all users: 15 a minute (trade-off, Sat's decision; replaces "no cap across users" above).** Every FPL request leaves from one server address. An import is four requests, so the cap is 60 user-triggered FPL requests a minute. Counted with `count_request` in Redis before FPL is called; over it the API returns 429 and the stored squad is kept. FPL's own limit is not published and was not measured, so 15 is a judgement. Given up: in a rush after a deadline some users wait a minute for their first import.

## #94 Security fix

- **Signing up again replaces an unverified account's username and password (trade-off, Sat's decision).** Options: keep returning 409 for an unverified address, replace the pending details on a new sign-up, ask for the password on the verification page, or create the user only when the link is clicked. With 409, an attacker who signs up first with someone's address blocks them, and the owner's "resend verification" then verifies the attacker's password. Replacing the details is what Wasp does and what Ory and Auth0 users ask for; only the owner of the inbox can click the link. Asking for the password at verification was rejected as unconventional, and creating the user at verification needs a migration and still verifies whichever link the owner clicks. During the address's 2-minute sign-up email cooldown the replacement sends no new email: the link sent in that time stays valid and verifies the new password. Waiting for the cooldown with a 429 was the first version; the security review showed that a squatter calling resend every 2 minutes would then block the owner's sign-up for good. Given up: an attacker who signs up again in the minutes between the owner's sign-up and their click can still have their password verified (Sudhodanan & Paverd, "Pre-hijacked accounts", USENIX Security 2022, recommend pruning unverified accounts and signing out sessions on reset; both are done, see below).
- **Password reset and password change delete every session of the user, including the current browser's (no trade-off, Sat's decision).** Signing out other sessions on reset is the paper's fix for an attacker who keeps a session after the owner resets. The user signs in again after a change.
- **bcrypt replaces argon2 (trade-off, Sat's decision).** Options: argon2 at its defaults (64 MiB per hash), argon2 at OWASP's minimum (19 MiB, `t=2`, `p=1`), or bcrypt. Chosen to cut memory: one hash adds 63.3 MiB of peak working set with argon2 and 0.03 MiB with bcrypt (`METRICS.md`), and hashes run in threads, so concurrent sign-ins add up. Given up: CPU time per hash rises from 74.7 ms to 206.4 ms at bcrypt's default cost of 12; bcrypt refuses passwords over 72 bytes, so new passwords are capped at 72 UTF-8 bytes (422); existing argon2 hashes no longer verify, which only affects local accounts because the site is not deployed.
- **Sign-in and password change limits count failures, not attempts (trade-off).** Options: a lockout until the user acts, or a counter that expires. Chose 10 failed sign-ins per email and 5 failed current passwords per user in 15 minutes, returning 429 until the window ends, plus 20 sign-ins per IP a minute. A lockout would let anyone lock an owner out on purpose. Given up: a slow guesser still gets 10 guesses per email every 15 minutes.
- **Sign-up is limited to 5 per IP in 15 minutes (no trade-off, Sat's decision).** Was 10 a minute.
- **CORS origins are a list setting, empty by default (trade-off).** Options: reuse `SITE_URL` or a separate `CORS_ORIGINS` list. Chose the list so local and production sites can both be named. Empty by default, so a slot without it allows no cross-origin calls. Given up: one more setting for each `.env`.
- **P2 dropped (no trade-off).** `imported_squad_players.player_id` has a foreign key to `players` with no `ON DELETE`, so a player in a stored squad cannot be deleted and the `KeyError` cannot happen.
- **Unverified accounts are deleted a week after sign-up, by a weekly DAG (trade-off, Sat's decision).** The whole-repository review found that an unverified account holds its username for good, so throwaway sign-ups could take names from real users. Options: delete stale unverified users, or ignore them when checking whether a username is free. Deleting also clears squatted addresses and needs no change to the username check. `created_at` already exists, so no migration. The `clean_unverified_accounts` DAG runs `@weekly` and deletes users with `email_verified = false` and `created_at` more than a week old, with their email tokens. Given up: an unverified account can live up to two weeks, and `created_at` is not reset when a sign-up replaces an unverified account's details, so a replacement made just before the week ends is deleted with the row.

## #96 Completeness fix

- **Changing the linked FPL team deletes the user's imported squads (trade-off, Sat's decision).** Options: delete the squads when the team ID changes, or store the team ID on each squad and treat a mismatch as stale. Chose deleting: no migration, and the next `GET` or refresh imports the new team's squad. The import and refresh cooldowns are cleared too, so a failed import of the old team does not block the new one. Saving the same ID again, or a rejected ID, keeps the squads. Given up: switching teams back and forth imports again each time; there is no lock on switching beyond the 5 team checks a minute per user.
- **Post-gameweek stats stay open until the gameweek is `data_checked` (trade-off, Sat's decision).** Options: mark a fixture complete when it is `finished`, or when its gameweek is `data_checked`. FPL adds bonus points and corrects events after the final whistle, so a `finished` fixture can still change. Chose `data_checked`: the run that sees the flag still reads `live` again and stores it before marking the fixtures complete. Given up: a finished fixture is read every hour until FPL checks the gameweek, and a double-gameweek player's `element-summary` is fetched each run. Whether FPL ever changes data after `data_checked` was not checked.
- **`GET /api/players?ids=` filters the list (trade-off).** Options: an `ids` filter on the existing list, a separate endpoint, or embedding `PlayerSummary` in Plans, squads and tier lists. Chose the filter: same response shape, combines with the other filters, and no change to the Plan, squad or tier list contracts. `ids` is repeated (`?ids=1&ids=2`), at most 100, each 1 to 2^31-1; IDs not stored are left out. Given up: a tier list of more than 100 players needs more than one request.
- **Only 5xx service errors are logged (no trade-off).** A 4xx is the client's mistake and is already in the response; the 502s from FPL are logged at warning level with their cause.
- **Sign-out removes the session from the user's session set (no trade-off).** `SessionStore.delete` takes the session so the set can be found; before, the ID stayed in the set until it expired.

## #17 Deploy the API to Oracle behind Caddy

- **The database server's certificate is checked against a CA file (trade-off).** Options: asyncpg's `ssl="require"`, which encrypts without checking who the server is, or an SSL context built from a CA file, which also checks the certificate chain and the host name. The connection crosses the public internet from Oracle to AWS, so the check was chosen. `DB_SSL_ROOT_CERT` names the file; empty means no CA file, as in local development and CI. Checked against a throwaway PostgreSQL with SSL on: the right CA connects over TLS 1.3, a wrong CA and a wrong host name are refused. Given up: the image carries Amazon's RDS CA bundle, downloaded when the image is built, so a CA Amazon adds later needs a rebuild.
- **The image is built on the server from a Git checkout (trade-off).** Options: build in GitHub Actions and push to a registry, build in Actions and copy the image over SSH, or build on the server. The repository is public, so the server clones it without credentials, and a deploy is one SSH command with no registry, no registry login and no ARM runner. Given up: the build uses the server's one CPU during a deploy, there is no store of past images (going back rebuilds the old commit), and a broken Dockerfile would only fail at deploy, so CI also runs `docker build`.
- **Migrations run before the services restart (trade-off).** `deploy.sh` runs `alembic upgrade head` in the new image, then replaces the containers. A failed migration stops the deploy with the old version still serving. Given up: the old code runs against the new schema for the seconds in between, and there is a short gap while the API container is replaced.
- **The deploy job is part of the CI workflow (trade-off).** Options: a separate workflow started by `workflow_run`, or a job in `ci.yml` that needs every other job and runs only on pushes to `main`. Chose the job: "after CI passes" is one `needs` line. Given up: a deploy cannot be re-run from GitHub without the checks running again; the documented SSH command does that.
- **App settings live in a file on the server; GitHub holds only the deploy key (trade-off).** Options: every setting as a GitHub secret written to the server on each deploy, or `deploy/.env` kept on the server. Chose the file: the database password and API keys never reach GitHub. Given up: changing a setting means editing the file over SSH and deploying again.
- **Caddy runs from its `reverse-proxy` command, with no Caddyfile (trade-off).** One site proxied to one service needs no file, and a changed command makes Compose replace the container. Given up: any further Caddy setting (headers, a second site) needs a Caddyfile.
- **The API trusts `X-Forwarded-For` from any address (trade-off).** Rate limits are per client address, and behind Caddy every request would otherwise come from Caddy's address. The API's port is not published, so only Caddy reaches it, and Caddy replaces the header a client sends (checked locally: a request sent with `X-Forwarded-For: 1.2.3.4` was logged with the caller's address). Given up: if the API's port is ever published, a caller could choose its own address for the rate limits.
- **The server's SSH host key is committed in `deploy/known_hosts` (no trade-off).** The deploy job refuses a server with another key. A host key is public.

## #18 Run Airflow in production

- **One Airflow image, built from `pipeline/Dockerfile`, for local and production (trade-off).** Options: keep the stock image and install the DAGs' packages when each container starts (`_PIP_ADDITIONAL_REQUIREMENTS`, what the local setup did), or build an image with the packages, `backend/app` and the DAGs inside. Installing at start downloads from PyPI on every restart of every service. Chose the built image, and the local Compose file now builds the same one, so the CI check that the DAGs import runs in the image production uses. Given up: the first local start builds the image (2.35 GB), and the package list has version ranges, not a lock file, as before.
- **Airflow runs at most 4 tasks at once (trade-off).** The default of 32 cost 729 MiB in the scheduler after four DAG runs against 434 MiB at 4 (`METRICS.md`). By the schedules at most three tasks start together: two branches of `hourly_sync` and `clean_email_tokens` on the hour. Given up: a fifth task waits for a slot.
- **The Airflow UI is bound to the server's loopback address and every user is an admin (trade-off, Sat's decision).** Options: a second Caddy site with a login, or no public address and an SSH tunnel. Chose the tunnel: nothing new is reachable from the internet and Caddy keeps its one-command setup. Given up: the UI needs an SSH session, and anyone with a shell on the server is an Airflow admin.
- **The scheduler starts after the API server is healthy (no trade-off).** In a local run of the production services, a task started before the API server answered and failed with "Could not reach the Execution API server".
- **Airflow's containers get only the settings the DAGs read (no trade-off).** The database, S3 and Discord settings are passed by name; the session secret and the Resend key stay with the API.
- **Airflow's metadata database is a PostgreSQL container with a volume on the server (no trade-off).** ADR 0003 puts it there. It is not backed up: losing the volume loses run history, not FPL data.


## #104 Frontend API layer: generated types, client, TanStack Query and dev proxy

- **Types and client come from `openapi-typescript` and `openapi-fetch` (trade-off, generator agreed with Sat).** Options: `openapi-typescript` with a hand-written `fetch` wrapper, `openapi-typescript` with `openapi-fetch`, or `orval`, which generates a function and a TanStack Query hook per endpoint. A hand-written wrapper takes the response type as a generic, so the path and the type it returns are not checked against each other. `openapi-fetch` derives the query, path, body and response types from the path string, and a wrong field or a missing required parameter fails `tsc` (checked with a throwaway file). `orval` generates far more code than the pages need. Given up: one more runtime dependency, and the JS bundle grew from 629.09 kB (150.92 kB gzip) to 661.00 kB (159.99 kB gzip) with TanStack Query and `openapi-fetch` together (`pnpm build` on `main` and on this branch). `openapi-typescript` 7.13.0 declares TypeScript 5 as a peer while the project is on 6.0.3; generation, `tsc` and the build all work.
- **Types are generated from the deployed API (trade-off).** Options: the deployed `/openapi.json`, or a local backend's. The deployed schema needs no backend running in the slot, and deploys follow every merge to `main`. It was byte-identical to `app.openapi()` from `backend/` on `main` (591fda3). Given up: if a deploy fails, the deployed schema lags `main` until the next one.
- **The dev server forwards `/api` to the deployed API by default (trade-off, Sat's decision).** Options: run the site on `localhost:5173`, which is in the API's `CORS_ORIGINS`, or proxy `/api` through Vite. The proxy makes every request same-origin, so any slot's `WEB_PORT` works and builders test against real data. `API_PROXY_TARGET` points it elsewhere, for example a local backend. Given up: development reads and writes production data; the visitor and session cookies are host-only, so they stay on `localhost`.
- **The CSRF token is fetched from `GET /api/session` for each state-changing request (trade-off).** Options: cache the token for the page's lifetime, or ask for it before each change. A password sign-in or a sign-out changes the token without a page load, so a cached token would need clearing in each of those places. Given up: one extra GET per change. The token goes in through `csrfHeader()` rather than a middleware because the schema marks `X-CSRF-Token` as required on all 23 state-changing operations, so a call without it does not compile.
- **Queries retry server and network failures twice and never retry a 4xx (trade-off).** TanStack Query's default retries every failure three times with growing delays, which holds a 404 or 422 behind several seconds of loading. Given up: a 4xx that would have succeeded on retry, such as a 429, is shown at once.

## #25 Clubs page

- **The position and club columns stay pinned while the table scrolls sideways (trade-off).** At 375px the table is about 620px wide, so it scrolls inside its panel. Options: scroll the whole table, or pin the first two columns with `position: sticky`. Pinned columns keep each row's club in view while reading goals, form and expected goals. Sticky cells in a table with collapsed borders let scrolled content show through at the container's edge in Chrome (seen at 375px in Playwright), and box shadows are not painted on cells in that mode. Chose separate borders with the row lines on the cells, plus a 4px `--surface` fill to the left of the position column. Given up: the table no longer uses shadcn's row borders, so its line rules are written in `league-table.tsx`.
- **Movement and form use `--ok` and `--bad` beside an arrow, a number or a letter (no trade-off).** DESIGN.md allows status colours only with an icon and a word; each cell also has a screen reader label ("Up 1 place", "Last 5, oldest first: won, ...").
- **The shadcn table was added without the `cn` npm package the CLI installed (no trade-off).** `shadcn@4.23.0 add table` added the unrelated `cn` package to `package.json` and imported `cn` from it; the import now comes from `@/lib/utils`, like the other `ui` components, and the package was removed.

## #22 Player page with charts

- **Charts use Recharts through shadcn/ui's `chart` component (trade-off).** Options: shadcn's `chart` (Recharts 3.8.0 underneath), or hand-written SVG. `DESIGN.md` says to build on shadcn/ui, and its chart wraps Recharts with the project's colour variables and tooltip styling. Recharts gives stacked bars that handle negative points (`stackOffset="sign"`), a second axis for BPS, tooltips that follow mouse, touch and arrow keys, and an accessibility layer, all of which hand-written SVG would need written and maintained here. The club pages will need charts too. Given up: the player page's chunk is 392.48 kB (115.59 kB gzip), mostly Recharts. It is lazy-loaded with the route, so the main chunk went only from 661.00 kB (159.99 kB gzip) to 664.06 kB (161.24 kB gzip) (`pnpm build` on `main` and on this branch). The registry item also installs an npm package called `cn` and adds `card.tsx`. Neither is used, so both were removed and the imports point to `@/lib/utils`.
- **A double gameweek is one bar split into one part per fixture; a blank gameweek is a dashed column (trade-off).** Options: one bar per fixture, so a double gets two columns, or one column per gameweek. One column per gameweek keeps the x-axis as gameweeks and shows the gameweek's total, which is what a manager scored. The "×2" mark and the dashed column mean the chart does not rely on colour, and the table lists each fixture on its own row. Given up: BPS in a double gameweek is the sum of both matches, while the tooltip and table show each match's BPS.
- **Past blank gameweeks are the gaps between the player's first match and the next gameweek (trade-off).** The API returns one entry per fixture the player has stats for and no entry for a blank. Options: start the chart at gameweek 1, or at the player's first entry. A player added mid-season has no entries before joining, and starting at gameweek 1 would show those weeks as blanks. Given up: a club that blanked before the player's first entry does not show that blank.
- **The match table is the chart's text alternative (no trade-off).** `frontend/CLAUDE.md` requires a text alternative or data table for charts. The table shows every number the chart plots, including blank gameweeks and each fixture of a double.

## #102 Describe every endpoint in the API documentation

- **The 422 that FastAPI generates gets one sentence for every operation that has it (trade-off).** Options: leave FastAPI's "Validation Error", or write the text per route. A per-route sentence would repeat the same fact on 28 routes, and the response is built by FastAPI, not declared by the route. The schema is post-processed in `app/api/openapi.py` next to the CSRF header, replacing the text only where a 422 already exists, so no status code is added. Given up: the sentence is the same on every operation and does not name the parameter that failed. Routes that declare their own 422 keep their own text.
- **Error reasons are written per route from the code path that raises them (no trade-off).** `error_responses` takes a reason for each status, and a shared constant is used only where the condition is the same.

## #103 Deploy only when backend, pipeline or deploy files change

- **A `changes` job lists the push's changed files with `git diff` and the `deploy` job runs only if it finds a deployed path (trade-off).** Options: a `paths` filter on the workflow, a third-party path-filter action, or a `git diff` step. A `paths` filter on the workflow would also skip the check jobs on pushes to `main`, which must keep running. An action is one more dependency to pin and trust. Chose `git diff` between the push's `before` commit and its head, which covers every commit in the push. If `before` is not in the clone, the job deploys. The `deploy` job is skipped, not failed, when nothing deployed changed. Given up: after a failed deploy, a later merge that touches no deployed path does not retry it; the deploy is re-run by hand (`README.md`). The deployed paths are listed in the workflow, so a new deployed folder needs adding there.

## #26 Fixture difficulty grid page

- **"Easiest run" sorts by an Ease score: every fixture adds 6 minus its difficulty (trade-off).** Options: the sum of the difficulties, the average difficulty per fixture, or a score that grows with each fixture. With one fixture per gameweek all three give the same order. They differ on doubles and blanks: a sum ranks a double as harder than a single fixture and a blank as the easiest gameweek, and an average ignores a blank and gives a double no credit. The Ease score counts a double twice and a blank as nothing, which matches what a manager gets from the run. Given up: Ease is this site's number, not FPL's, so the page explains it under the grid, and a double against two clubs rated 5 (Ease 2) ranks below one fixture rated 1 (Ease 5). Clubs level on Ease keep the API's order, by club code.
- **The order is chosen with two filter chips, built on shadcn's toggle group (trade-off).** Options: chips above the grid, or a clickable "Ease" column header. Chips are in `DESIGN.md`, name both orders in words and are easy to hit on a phone, where the Ease header is 36px wide. Radix gives the pair radio semantics and arrow-key movement. Given up: two more `ui` files (`toggle.tsx`, `toggle-group.tsx`), restyled as pills with the tokens. Clicking the selected chip is ignored, so one order is always selected.
- **On phones each fixture stacks the opponent over the difficulty so the grid needs no sideways scroll (trade-off).** Options: keep one line per fixture and scroll the table inside its panel with the club column pinned, as the league table does, or stack. Five gameweeks side by side are the point of the page. Measured in Playwright with the panel's 16px padding: "CHE H" in 10px mono is 30px wide, and a fixture block is 42.8px wide on a 375px page, 39.7px on a 360px page and 31.7px on a 320px page. The table has a fixed layout, so it never scrolls sideways. Given up: phones show 10px text in the cells, and a 320px page leaves 1.7px to spare in each block, so by the arithmetic the text stops fitting at about 311px. The first version cut the panel's padding to 8px below 640px to widen the blocks; `DESIGN.md` gives a dense panel 16px, so it is now 16px at every width (review round 2).
- **A double is two blocks in one cell and a blank is a cell marked "Blank" (no trade-off).** Neither relies on colour, and each has a screen reader label ("Double gameweek:", "Blank gameweek, no fixture"). Production had no double or blank in gameweeks 15 to 19, so both were checked with a response changed in the browser.
- **The wordmark's text is hidden while the top bar is too narrow for it, by a container query (trade-off).** With two links the bar's contents need 377px (wordmark 123px, links 98px, pill 124px, two 16px gaps), which is a page 417px wide with the 20px gutters (measured in Playwright). Options: a viewport breakpoint, a container query on the bar, or a menu for the links on phones. The first version used a 400px viewport breakpoint, taken from the 375px check, and the pill overflowed its gutter in pages 400 to 416px wide (review round 1). A viewport breakpoint also counts a desktop scrollbar as page width, so a 420px one would still overflow in a 430px window with a 15px scrollbar. The bar is now a container and the text is hidden while it is under 380px wide, so the rule follows the width the bar has. After the change the pill stayed inside the gutter at every window width from 331 to 480px, and the text first shows in a page 420px wide. Given up: phones narrower than that show the brand as an icon, with the name kept for screen readers; the 380px figure depends on the links' labels, so a third link needs it measured again, and a menu will be needed once more pages are linked. With two links and the icon alone the bar needed a page 316px wide, so a 320px phone fitted. #30 then added a third link and measured again: the text is now hidden while the bar is under 430px wide, and the bar needs a page 339px wide, so on a 320px page "Load my squad" runs 18.6px into the 20px gutter (figures in the #30 entry).
- **The shadcn toggle group was added without the `cn` npm package the CLI installed (no trade-off).** As with the table (#25) and chart (#22), the imports point to `@/lib/utils` and the package was removed. No dependency was added.

## #27 Home page

- **The live section is slotted into the landing canvas through a new `<sc-slot>` tag and a `[data-live]` boundary (trade-off).** Options: put the countdown, top players and fixtures above or below the canvas as a separate React tree, rewrite the canvas as React components, or slot React nodes into the template. The section belongs directly under the hero, which is in the middle of the canvas, and a rewrite of the 561-line template is far outside this issue. `<sc-slot value>` renders a React node from the template's values, and inside `[data-live]` Tailwind's preflight applies again and the canvas's link and focus rules do not, so the section uses the shared components and tokens unchanged. Given up: one more template tag, and three canvas selectors (`preflight-reset.css`, two in `page.css`) that must keep excluding `[data-live]`.
- **The landing page's squad of real players is built in the browser from the top players endpoint (trade-off, Sat asked for real data on the issue).** Options: hard-code real player IDs, add a backend endpoint that returns a squad, or build one from `GET /api/players/top?by=total_points&limit=10` and `GET /api/fixtures/difficulty`. Hard-coded IDs go stale with every transfer and injury, and a new endpoint needs a backend issue of its own. `story-squad.ts` picks the highest scorers that fill 2-5-5-3 with at most three per club, swaps in cheaper players while the squad costs more than £100.0m, starts the eleven with the highest FPL expected points in a 3-4-3 and captains the highest. On 6 December 2026 the squad cost £90.7m and passed all four checks in the Plan demo. Given up: the squad comes from 40 players, so it is an illustration and not the best squad; it changes whenever the rankings do; the API has no shirt numbers, so the tokens show none.
- **Real players only show numbers the API has; the scripted tour, the Tier List and the Scorecard stay sample data (trade-off).** Options: real players in every scene, or real players only where the API has the numbers. The tour's scenes need events that have not happened: a signing that breaks the club limit, a player at 50%, predictions and a Scorecard. Showing those with real names would state things about real players that are not true. The hero, the cards around the pitch, the phone layout's player table, "Follow your players" and the Plan demo use real players with FPL's expected points, labelled as FPL's, and say that our Prediction arrives in January. Given up: the page mixes real and sample content, so each tour step is labelled "sample squad" or "sample numbers" and the footer says which parts are sample.
- **One top players request serves the tables and the squad (trade-off).** Options: `limit=5` for the tables and `limit=10` for the squad, or one `limit=10` request that the tables cut to five. Five per position cannot fill a squad of 15 within the club limit and the budget, and two requests would fetch the same rows twice. The page sends three GETs on load (`/api/players/top`, `/api/fixtures`, `/api/fixtures/difficulty`), seen in Playwright; choosing "Form" sends one more. Given up: the tables receive ten rows and show five.
- **When the stored next deadline has passed, the page asks for the following gameweek (trade-off).** `GET /api/fixtures` returns the gameweek flagged as next, which the hourly sync moves on, so for up to an hour after a deadline it returns a gameweek whose deadline is over. Options: show "deadline passed" until the sync runs, or request `gameweek + 1` until a deadline is in the future, stopping at gameweek 38. The page does the second, and a timer refetches one second after the deadline while the page is open. Checked in Playwright with the response's deadline changed: a deadline an hour ago sent `GET /api/fixtures` then `GET /api/fixtures?gameweek=16`, and a deadline nine seconds ahead switched the countdown and the fixtures to gameweek 16 without a reload. Given up: one extra request per visit in that hour, and the browser's clock decides when the deadline has passed.
- **The countdown and the fixtures share one request (no trade-off).** The deadline is in the gameweek fixtures response, so they load and fail together and each shows its own state; top players load and fail on their own.

## #30 Insights page

- **Player names link to `/players/:id` before the player page exists (trade-off, Sat's decision).** Options: link now, show names as plain text until #22 merges, or block #30 on #22. Linking now means #22 only has to use the same path, matching `GET /api/players/{player_id}`. Given up: until #22 merged, the 70 links opened the not-found page. #22 has since merged, and the links open the player page (checked in the browser).
- **Each panel shows its own endpoint's loading and error state (trade-off).** Options: one loading and error state for the whole page, or one per panel. The five lists come from two endpoints, so with per-panel states a failed endpoint still leaves the other endpoint's lists readable. Given up: a failed endpoint shows the same error in each panel it feeds (up to three).
- **An empty list shows one sentence and no button (trade-off).** `DESIGN.md` asks for "one sentence and one action". The only action available is reloading data that changes once an hour, and no other list or page could stand in for an empty one. Given up: the empty state does not match the spec's action.
- **The three short lists sit side by side from 1100px, not 900px (trade-off).** At 1000px, 30 names and club lines were cut off in the three-column layout (measured in the browser); from 1100px, none were. Given up: between 900px and 1100px those three lists stack.
- **The player portrait is the abstract silhouette with no shirt number (no trade-off).** `DESIGN.md` forbids player photos, and the API has no shirt number.
- **The update time uses the `LastUpdated` component from #25 (trade-off).** This branch had its own `DataUpdated`, which also showed the time zone; `main` gained `LastUpdated` for the Clubs and Player pages while #30 was in review. Options: keep both, or use one. One component gives every page the same wording and date format. Given up: the Insights page no longer shows the time zone.
- **The lists use the shared shadcn `Table` from #25 with its padding as shipped, inside a container with an 8px negative margin on each side (trade-off, Sat's decision after review round 4).** Options: keep this branch's own `<table>`, use the shared `Table` with the padding on its outer edges removed, or keep shadcn's padding and pull the table out by the same 8px. The shared `Table` gives one header and row-line style across the site. The second option was built first and broke `DESIGN.md`'s "shadcn's built-in padding stays as shipped". With the negative margin the text still lines up with the panel title and the name column keeps its width: no name or club line is cut off at 375, 900, 1000, 1100 or 1440px (measured in the browser). The portrait is 25 x 34px and the name's line is 18px high, so with shadcn's 8px above and below a row without news is 50px plus its row line. Given up: the portrait is 4px shorter than the first version, and the row lines and hover highlight run 8px past the panel's text on each side.
- **Step-ups are shown as two lists, "Minutes" and "Points" (trade-off, asked for by Sat after review round 4).** The API returns the top five of each metric in one list, so a player can be in it twice (seen live: Muniz and Emegha), and only the unit told his two rows apart. Options: one list with a label on each row, or one list per metric under its own heading. A heading names the metric once and no player is in one table twice. Given up: the Step-ups panel has two column-header rows and is taller than the panels beside it.
- **With three links, the top bar hides the wordmark's text under 430px and tightens its gaps under 330px (trade-off).** #26 added "Fixtures" while #30 was in review, and with "Insights" as a third link the bar was 339px wide in the 320px available on a 360px page, so "Load my squad" ran 19px past the gutter (measured in the browser). Options: tighter gaps, or a menu button on phones. Chose tighter gaps; a menu changes how every page is reached and belongs in its own issue. The widths, measured in Playwright: with the wordmark's text the bar needs 424px (wordmark 123px, links 161px, pill 124px, two 8px gaps), so the text is hidden while the bar is 430px or narrower and first shows in a page 470px wide. With the icon alone it needs 323px. While the bar is 330px or narrower (a page up to 370px), the links are 8px apart in place of 16px and the pill has 12px of padding in place of 16px, and it needs 299px. Checked at every page width from 305 to 685px: from 339px up, the pill stays inside the gutter with at least 8px between the bar's three parts. Given up: below 339px the pill runs into the gutter (18.6px of the 20px at 320px, with no sideways scroll), the links sit 8px apart on the narrowest phones, and a fourth link will not fit without a menu.
- **A failed refresh keeps the lists that are already on screen (no trade-off).** The panel shows the error only when it has no data, as the Clubs and Fixtures pages do. With data on screen and both endpoints answering 500 to a refetch, the seven tables stayed (checked in the browser).
- **Every route sits under one root route that renders React Router's `<ScrollRestoration />` (trade-off, Sat's decision after review round 7).** A link clicked far down a page opened the next page at the old scroll position: from the last row of `/insights` in a 1440px window, `/players/432` opened at `scrollY` 1358 with its heading 1241px above the window, and in a 375px window at 2195 with the heading 2079px above. Options: put the component in `AppShell`, which leaves out `/`; write an effect that jumps to the top when the path changes; or wrap every route in one root route with React Router's component. The root route covers `/` too, and the component also returns back and forward to the earlier position and scrolls to a `#section` link's target, which an effect of our own would have to rebuild. After the change the player page opens at `scrollY` 0 with its heading 117px from the top at both widths, and back returns to 2449 (1440px) and 5185 (375px). Given up: the component stores scroll positions, numbers only, in `sessionStorage`.
- **An entry made by a full page load gets its own scroll key for each load (trade-off, review round 8).** React Router gives every full-load entry the key `"default"`, so a page opened by a plain `<a href>` took the position saved for the page before it: the reviewer saw `/insights` open at 591 from the landing page's header link, and the landing page open at 2449 from "Load my squad". Options: write a key into `history.state` before the router starts, which depends on the router's private state format; make every plain link a router link, which the landing page's HTML template cannot do; or pass `getKey` and map `"default"` to a key made from the page load's start time. With `getKey`, a full load never finds a position saved by another load, and back and forward inside one load still work. "Load my squad" in the top bar is also a router link now. After the change, the header link from the landing page at 3324 opened `/insights` at 0. Given up: a reload opens the page at the top (far down `/insights` it came back at 591 with the shared key and 911 before `<ScrollRestoration />`, so it was never restored correctly), and browser back to a page from an earlier full load is not restored exactly (the landing page left at 3324 came back at 1254).
- **Smooth scrolling is on only while the landing page is mounted (trade-off, review round 8).** `index.css` set `scroll-behavior: smooth` on `html` for the landing page's section links (#5), and the router's scroll on a page change followed it: the reviewer measured 488 to 1416ms, past `DESIGN.md`'s 300ms for tool pages. Options: remove smooth scrolling and have the landing page scroll its own section links in script; or keep the CSS rule behind a class that the landing page sets in a layout effect. The class needs no click handling. `<ScrollRestoration />` is rendered before the route so that its scroll runs before the landing page sets the class, and the class is removed before the next page's scroll. After the change a player page was at `scrollY` 0 within 109 to 127ms of the click (300ms allowed), and the six section links end where they did before. Given up: the order of two elements in `RootLayout` matters, and it is stated in a comment there.
- **FPL's news line is not part of the player link (trade-off, asked for by Sat after review round 6).** The link's overlay covered the news, so the text could not be selected and a click on it opened the player page. Options: keep the whole cell as the link, or lift the news above the overlay. The news is the one text in the lists a reader may want to copy. Given up: a tap on the news text does nothing while the rest of the cell opens the player.

## #112 Return FPL's player and club codes for Premier League images

- **`code` defaults to 0 in the database, and 0 means no image (no trade-off).** The issue requires not null and the migration cannot read FPL or S3, so the column is added not null with a default of 0 that stays. Existing rows hold 0 until the next hourly sync overwrites them with FPL's code, and an insert that omits `code` (the old pipeline code during a deploy) gets 0 instead of failing. The parser reads a missing or `null` `code` as 0, because not every FPL player or club has an image, so such a row is stored as 0 and the sync does not fail. A `code` that is present but not an integer is still a shape error that saves nothing. A stored player missing from FPL's list is not rewritten by the sync (`mark_unlisted_unavailable` leaves `code` alone), so he keeps 0; Sat accepted this on the issue. Pipeline tests cover both cases. The OpenAPI description of every `code` field says 0 means no image.
- **The API returns the code only, never an image URL (no trade-off).** The issue sets this; the frontend builds the URL.

## #34 Sign-in page

- **The session is one TanStack Query (`['session']`) that every reader shares (trade-off).** Options: a Zustand store filled after sign-in, or a query on `GET /api/session`. The server owns the session, and it can end without the page knowing (a password change in another tab, expiry). A query is refetched on focus and after each sign-in, sign-out and password change, so the top bar and the route guard read the same answer. Given up: sign-in waits for one extra `GET /api/session` before it leaves the page, and each state-changing call makes its own `GET /api/session` for the CSRF token (`csrfHeader`, from #104) on top of the query.
- **A verified email lands on `/email-verified`, reached through `return_to` (trade-off, suggested to Sat on the issue).** The API's verification link signs the user in and redirects to the stored `return_to`. Options: send them to the sign-in form with a success message, which asks a signed-in user to sign in again; add a query flag to the page they came from and show a toast, which every page would have to read; or a page of its own. Sign-up and resend send `return_to=/email-verified?return_to=<page they came from>`, so the backend needed no change, and the page's one button continues to that page. The page sits behind the sign-in guard, so it cannot claim a verification to someone who is signed out. Given up: one more click before the page they wanted, and a nested `return_to`.
- **An invalid or expired verification link shows its error on the sign-in page (no trade-off).** The API redirects there with `error=link_invalid` (Sat's decision on the issue). The page offers the resend page next to the message. The two Google codes from the 1 December comment are not handled: there is no Google sign-in (Sat's answer on the issue).
- **A 403 from sign-in is shown as "not verified", with the resend link (trade-off).** The API answers 403 both for an unverified account and for a missing CSRF token, and tells them apart only in the message text. Options: compare the message with the backend's sentence, or go by the status. The page shows the API's own message either way and adds the link on any 403. Given up: a CSRF failure would also show the resend link under its message.
- **A 409 from sign-up is put next to the username when the API's message contains "username", otherwise next to the email (trade-off).** The API returns one status for both conflicts and no field name. Options: ask for a field code in the response, which needs a backend issue, or read the message. Given up: the placement depends on the backend's wording ("Username taken", "An account with this email already exists").
- **The forms check their own fields and turn the browser's validation off (trade-off).** Options: `required`, `type="email"` and `pattern` with the browser's messages, or `noValidate` with the checks in `validation.ts`. The browser shows its message in a bubble at one field at a time and in its own words; the acceptance criteria ask for messages next to the field. The checks mirror the API's limits (username pattern, password of 10 characters to 72 bytes), and the byte limit is counted with `TextEncoder`, which the browser's `maxlength` cannot do. Given up: the limits are written twice, here and in the backend's schema.
- **After a password reset or change the sign-in page says so through `?notice=password_changed` (trade-off).** Options: router state, or a code in the URL like the API's `error=link_invalid`. A code survives a reload and no text from the URL is shown. Given up: the notice shows again if the URL is opened again.
- **The password form is its own page, `/account/password`, behind a guard (Sat's decision on the issue).** There is no settings page on `main`; #35 owns it. `RequireSignIn` wraps protected routes in `routes.tsx` and sends a signed-out visitor to `/sign-in?return_to=<this page>`; #35 can put its routes under the same guard.
- **The top bar gained an account entry and stays one row (trade-off).** Options: a menu button for the links on phones, or make the bar's parts narrower as it shrinks. A menu changes how every page is reached and belongs in its own issue (as the #30 entry says). Signed out the entry is a "Sign in" link; signed in it is the user's initial in a circle that opens a menu with the name, "Change password" and "Sign out". A first version showed the username beside the circle; a twenty-letter name needed its own width rule in each of the two bars, so the name moved into the menu and the button's label. The rules, by the bar's own width: up to 430px the sign-in link is an icon and the circle's button is 24px wide (20px before review round 1, under the 24px a touch target needs); up to 400px the pill reads "Load squad" with 12px padding and the gaps are 8px; up to 330px the gaps inside the two groups are 6px; the wordmark's text shows above 480px (430px before). Measured in Playwright at every window width from 320 to 1300px against the local API, with nothing allowed to shrink: the bar fits from a page 337px wide signed out and 343px signed in (the #30 entry measured 339px before this change), with no sideways scroll at any width. Given up: under those widths the pill runs into the 20px gutter, by 17.2px signed out on a 320px page (18.6px in the #30 entry), and by 23.2px signed in, which puts 3.2px of the pill past the screen's edge; "my" is dropped from the pill on phones; the sign-in link is an icon without visible text on phones; the name is one click away.
- **The landing page's top bar shows the same account entry, slotted into the canvas template (trade-off).** Signing in without a `return_to` lands on `/`, and that bar is static HTML in `features/home/canvas/page.html`, so the first version showed no sign of the session there (seen in the local test). Options: leave the landing page as it is, or pass the React entry through the template's `<sc-slot>` from #27. It is slotted inside a `[data-live]` wrapper, and the template's `<nav>` is now a size container so the entry's width rules work there too. With the entry the bar's eight links need 927.5px (measured), so they are hidden while the bar is under 930px wide, by a container rule in `page.css`, and their gap went from 32px to 28px. Measured the same way as the other bar: it fits from a page 337px wide signed out and 343px signed in. The menu has a z-index of 70, above this bar's 60, so its top edge shows (review round 1). Given up: the landing page's links now show from a page 994px wide instead of 901px, and three canvas files changed for one top bar item.
- **`Toaster` is mounted once in `RootLayout` (no trade-off).** A failed sign-out has no page of its own to show an error on, so it uses a toast, and the account entry is on every route including `/`. The styleguide's own `Toaster` was removed so that a toast shows once.
- **The shadcn label was added without the `cn` npm package the CLI installed (no trade-off).** As in #22, #25 and #26, the import points to `@/lib/utils` and the package was removed. No dependency was added.
- **The real flows were checked against a local API, not production (Sat's decision on the issue).** The dev server normally proxies to production, and sign-up there would leave test accounts. The backend from this branch ran on the slot's `API_PORT` against a temporary database and the slot's Redis database, with `API_PROXY_TARGET` pointing the dev server at it. The backend has no local email delivery, so a wrapper outside the repository replaced its email sender, the same dependency the backend's tests replace, with one that writes each link to a file. Given up: Resend, the production cookie domain and CORS were not exercised; Sat checks configuration by hand and the reviewer tests against production.
- **Every dropdown menu stays still under `prefers-reduced-motion` (no trade-off, review round 1).** The account menu put a menu on every page, and shadcn's enter and exit animation ran with reduced motion on. `motion-reduce:animate-none` alone loses to the `data-[state=open]:animate-in` rule, which is more specific, so the class is written per state in `dropdown-menu.tsx`. With reduced motion emulated in Playwright the open menu's `animation-name` is `none`; without it, `enter` for 0.15s.
- **After a failed check, focus moves to the first invalid field (trade-off, review round 1).** Options: a live region that announces the errors, or moving focus. Each input already points at its message with `aria-describedby`, so focusing it makes a screen reader read the label and the message, and it puts a keyboard user where the fix is. `AuthForm` renders the page's errors with `flushSync` and then focuses the first input marked `aria-invalid`. An error the API puts on a field (a 409, a wrong current password) moves focus the same way when the request ends (asked for by Sat after review round 2). Given up: an API error shown in the form's message box does not move focus; that box has `role="alert"`.
- **`return_to` with a control character falls back to the home page (no trade-off, review round 1).** A tab in the path made React Router refuse the navigation, which left sign-in stuck after a 200 and crashed `/email-verified`. The check now rejects Unicode control characters, as the backend's `isprintable()` check does.
- **A signed-in visitor who opens `/sign-in` or `/sign-up` is sent to the home page (trade-off, Sat's decision after review round 2).** Options: a message saying they are signed in, the `return_to` path, or the home page. Sat chose the home page; there is no account page on `main` to send them to. The redirect waits until the session is not being read: after a password change the page navigates to `/sign-in?notice=password_changed` while the session is still read again, and a redirect on the old answer would skip that notice (checked with the session answer delayed by 700ms). On sign-in it applies only before the form is submitted, so a successful sign-in still goes to `return_to`. Given up: on a direct load the form shows until the session answers.
- **A 403 outside the sign-in form gets the site's own sentence (trade-off, agreed with Sat after review round 2).** Options: a code in the API's error body, matching the API's message with a regex, or the HTTP status. The API's body has only `detail`, so a code needs a backend change, and a regex breaks without notice when a message is reworded. Outside sign-in the API answers 403 only when the CSRF check fails, so the status is enough there: the user reads "The request was refused. Reload the page and try again." instead of "Missing or invalid CSRF token.". Given up: on sign-in a 403 still shows the API's sentence, because it is also the answer for an unverified account.
- **The change-password form has a hidden username field holding the user's email (no trade-off, review round 2).** Chrome logged "Password forms should have (optionally hidden) username fields" on the page; with the field it no longer does. The reset page still logs it: it has only the link's token, and the API does not say whose it is.
- **A new password is typed twice and can be shown (trade-off, Sat's decision after review round 3).** Options: a confirm field, a show and hide button, or both. Sat chose both. Sign-up, reset and change-password have a confirm field that the form compares before sending; the API still receives one password. Every password field, the sign-in and current-password ones too, has an eye button that switches the input between `password` and `text`. Each field has its own button, named after its label ("Show confirm password"), so a screen reader can tell them apart. Given up: one more field to fill on three forms. The button is the existing shadcn `Button` inside `Field`; the shadcn registry was not searched for an input-with-button component because its MCP server did not connect in this session.

## #35 Account, privacy and deletion pages

- **Username and FPL team ID are two forms, each with its own Save (trade-off).** Options: one form with one Save that sends both fields in a single `PATCH /api/me`, or one form per field. The API answers with a status and one message for the whole request, and 422 covers both a badly formed username and a team ID that FPL does not know, so one form would have to guess the field from the status. With one form per field, every answer belongs to the field that was sent, and it is shown under that field. Given up: a user who changes both presses Save twice, and the page has two secondary buttons and no primary one.
- **The format rules are also checked in the browser before the request (trade-off).** Options: send everything and show the API's answer, or check the format first. The API's 422 for a badly formed value is a list of validation errors, not a sentence, and the client turns it into "Request failed with status 422". The page checks the username against 3 to 20 letters, digits or underscores and the team ID against a whole number from 1 to 2147483647, the rules in `MeUpdate`, and sends nothing while they fail. Given up: the rules are written in two places. A taken username (409), an unknown team ID (422), too many checks (429) and FPL being unreachable (502) still come from the API.
- **Deletion is confirmed in a shadcn alert dialog, not the existing dialog (trade-off).** Options: `Dialog`, which closes on a click outside it, or `AlertDialog`, which has the `alertdialog` role, closes only by its buttons or Escape and puts focus on the cancel button when it opens (checked in the browser). Given up: one more `ui` file, restyled with the popover tokens. As with the toggle group (#26), the CLI added the unrelated `cn` npm package; it was removed and no dependency was added.
- **After deletion the dialog says the account is deleted and its one link loads the home page as a new page load (trade-off).** Options: navigate inside the app and clear the query cache, or a full page load. The first version navigated with React Router's `flushSync` option and then called `queryClient.clear()`; React Router logged that `flushSync` is unavailable with the `RouterProvider` this app uses, and clearing the cache after the navigation can cancel requests the home page has just started. A full page load drops every cached response of the deleted user without depending on that order. Given up: the home page loads from scratch, and the confirmation is a dialog the user must leave by its link (Escape does not close it).
- **A page under the sign-in guard gets the user from the guard (trade-off).** Options: let the account page read the session and handle "loading", "failed" and "signed out" itself, or have the guard's layout route pass the user to its child routes. With the layout route a page under it always has a user (`useSignedInUser`). This branch first had a guard of its own, `RequireUser`, with its own session hook and `api/session.ts`. #34 merged first with `RequireSignIn`, `use-session.ts` and `fetchSession` in `api/auth.ts`, so when `main` was merged in, this branch's three files were removed, `/account` went under `RequireSignIn`, and that guard now passes the user as the outlet context. Given up: `RequireSignIn`, written for #34, changed in this PR (the outlet context and one hook were added).
- **The account menu links to `/account` (no trade-off).** `frontend/CLAUDE.md` asks for a page to be linked from the top bar. The menu arrived with #34, after this branch was written, so the "Your account" entry was added when `main` was merged in.
- **The shared `Input` now follows `DESIGN.md`: 44px high, 12px radius, on `--surface-2`, no shadow (no trade-off).** It was shadcn's default and was used only on `/styleguide`.
- **The self-check ran against a local backend, not production (Sat's decision on the issue).** `API_PROXY_TARGET` pointed the dev server at this slot's local API, with its own PostgreSQL database and Redis database. Given up: the pages have not been tried against the deployed API.
- **The delete dialog cannot be closed while its request is running (no trade-off, review round 1).** "Keep my account" and Escape closed the dialog while `DELETE /api/me` was still in flight, the account was deleted anyway and the page said nothing. The dialog now ignores a close while the request is pending and "Keep my account" is disabled until it answers. Checked with the request held in the browser and then released to the local API: the dialog stayed open and showed "Your account is deleted." after the 204.
- **Dialogs stop animating under reduced motion with `motion-reduce:data-[state=open]:animate-none` and the same for `closed` (trade-off, review round 1).** Options: `motion-reduce:animate-none`, as `skeleton.tsx` uses, or the variant that also names the state. The first was measured with reduced motion emulated and the alert dialog still reported `enter 0.2s`: the `data-[state=open]:animate-in` rule has an attribute selector and wins. With the state named in the variant, the overlay and the content of the alert dialog and of the dialog report `none`, and without reduced motion they still report `enter 0.15s` and `enter 0.2s`. Given up: two longer class names on each of the four elements.
- **While the delete runs, "Delete my account" is `aria-disabled`, not `disabled` (trade-off, review round 2).** Options: `disabled`, or `aria-disabled` with the click ignored while the request is pending. A disabled button loses keyboard focus: after a failed delete the reviewer found `document.activeElement` was `<body>` and no button showed a focus ring. With `aria-disabled` the button keeps focus. Checked in the browser against the local API: with the request held, Enter and a click on "Deleting" sent nothing more (one `DELETE` in total), and after a failed delete the focus was still on "Delete my account" with `:focus-visible` matching. Given up: the dimming is one class at the call site (`aria-disabled:opacity-50`), because the shared Button only styles `disabled`.
- **A badly formed username gets a message about what is wrong with it (no trade-off, review round 2).** The single message repeated the help line under it. Wrong characters and a wrong length now have a message each, and the length one gives the number typed. The two checks together accept the same usernames as the API's pattern.
- **Save is `aria-disabled`, not `disabled`, when nothing has changed or a save is running (trade-off, review round 4).** Options: `aria-disabled` with the submit ignored, or keep `disabled` and move focus to the input after a save. A disabled Save lost keyboard focus: after Enter on Save the reviewer measured focus on `<body>`, during the request and after "Saved". Moving focus to the input was not tried: it takes focus away from the button the user pressed. Checked in the browser against the local API: with the request held, focus stayed on "Saving" and a second Enter sent nothing (one `PATCH`); after "Team linked" focus was still on Save with `:focus-visible` matching; Enter on the unchanged Save and a click on it sent nothing. Given up: Save is a tab stop also when there is nothing to save, and the dimming is two classes at the call site, because the shared Button only styles `disabled`.
- **The field shows what was sent (no trade-off, review round 4).** The value was trimmed for the request and left untrimmed in the field. Submitting now puts the trimmed text back in the field, also when nothing is sent.

## #116 Show player photos and club crests from FPL codes

- **Photos use the `110x140` path, the only size the FPL website asks for (trade-off).** Checked on 7 December 2026 in the FPL website's script bundle: its player photo component builds `https://resources.premierleague.com/premierleague25/photos/players/110x140/{code}.png` and names no other size. That file is a 220 x 280px PNG with a transparent background; Haaland's is 89,928 bytes. Options: that path, or `40x40`, which the image server also answers (an 80 x 80px PNG, 14,551 bytes for the same player) but which the FPL website's bundle does not mention; `250x250` answers 403. Chose the path the FPL website uses, because a size nothing official links to can be removed without notice. Given up: a 25 x 34px portrait in a table downloads the same file as the 110 x 140px one on the player page, about six times the bytes of the small file. Images below the fold load lazily.
- **A crest comes from `badges-alt` on dark surfaces and `badges` on light ones (trade-off).** The FPL website's badge component builds `premierleague25/badges/{code}.svg` and switches to `badges-alt` when its theme is dark. Both folders answered 200 for all 20 clubs. Options: one folder everywhere, or pick by the surface behind the crest. Looked at both sets on the site's backgrounds: on black the `badges` Spurs crest is navy on black, and on the light difficulty colour the `badges-alt` Spurs, Liverpool and Forest crests are white on `#E5E5EA`. So `clubCrestUrl` takes the surface, and a fixture chip or grid cell passes "light" for difficulty 1 to 3 and "dark" for 4 and 5. Given up: the helper has a second argument, and a crest placed on a new light surface must say so.
- **The fallback is decided by the image's `error` event, remembered per URL (no trade-off).** The image server answers 403 with an XML body for a code it has no image for, which the browser blocks and reports as a load error (seen on `/styleguide` with code 999999999). `useImage` keeps the URL that failed, so a slot whose player changes, as in the landing page's hero, tries the new photo.
- **A crest that is missing leaves its box empty beside the three-letter code (trade-off).** Options: remove the box, so the code moves left, or keep it. Kept: the codes in a column stay aligned and nothing moves when a crest fails after the row is drawn. Given up: a club with `code` 0 shows a gap before its code.
- **Small portraits enlarge the photo 1.5 times from the top (trade-off).** The photo shows a player to the waist, so at 25 x 34px the whole photo leaves a face a few pixels wide. Options: show the whole photo at every size, or enlarge it around the head in small frames. Given up: the crop is one fixed scale and relies on FPL framing every photo alike; it held in the screenshots of the home, insights and player pages taken on 7 December 2026.
- **A crest's alt text is the club's name, and empty where the API gives only the code (trade-off).** Fixture opponents are `ClubRef` objects with no `name`. Options: repeat the three-letter code as alt text, or leave it empty. The code is always printed beside the crest, so repeating it would make a screen reader say it twice. Given up: those crests have no alt text of their own.
- **On phones a fixture block stacks the crest over the opponent's code and the difficulty (trade-off).** Below 640px a block is 42.6px wide on a 375px page and "CHE H" is 30px (measured in Playwright), so a crest does not fit beside the code. Options: no crest in the cells on phones, as first built, or a third line for it. Sat chose the crest after review round 1: a club is recognised by its crest more easily than by its code. The block is 52px tall on phones (was 40px) and has no side padding, so the 30px text fits the 31.6px block on a 320px page. The row header stacks its crest over the code the same way, which keeps the club column at 36px: widening it to 56px cut each block to 27.6px on a 320px page. Given up: the grid of 20 clubs is 240px taller on phones (page height 1,763px against 1,523px at 375px, measured).
- **The landing story draws real players with the shared photo component, and sample players keep the drawn silhouette (trade-off).** The canvas script creates `PlayerPhoto` and `ClubCrest` elements and the template shows them through `<sc-slot>` (#27), in place of 20 silhouettes and the club codes in text. The scripted tour's players are invented (#27), have no `code`, and keep their silhouette and plain club code. Given up: the hero shows the 220 x 280px photo at 440 x 600px, so it is soft; the FPL website has no larger size. The "Next three" callout is 270px wide (was 240px) and lists fixtures without the dots between them, because three crests made its content 228px wide in the 206px available.
- **The home page's top players and fixtures sit side by side from 1200px, and the position tables pair up by the panel's width (trade-off).** With the split at 900px, each position table was 206px wide on a 900px page and a photo left the name 20px (measured). Options: hide the photo while a table is narrow, as first built, or give the tables more room. Sat chose the photo at every width after review round 1. The split moved from 900px to 1200px, and the panel shows two tables per row only when it is at least 624px wide (a container query), which is two 272px tables. At 1200px the panel is 634.6px wide in a window with a 15px scrollbar (measured). A split at 1180px was tried first: with that scrollbar the panel was 622.9px there, so the four tables stacked beside the fixtures. `DESIGN.md` names 900px as the breakpoint where split layouts become one column; this section is an exception to it. Measured after the change: the photo is shown at every width from 320px to 1440px, and no name is cut off from 345px up; at 320px one of 20 ("Calvert-Lewin") ends in an ellipsis. Given up: in pages 900 to 1199px wide the fixtures are below the top players instead of beside them, and in pages 640 to 679px wide the four tables are in one column (1,244px tall against 635px in two).
- **Insights panels have 16px padding below 640px (trade-off).** With the crest added to the club line and 24px padding, 70 club lines were cut off by up to 15px on a 360px page (measured). `DESIGN.md` allows 16px in a dense panel, and the home page's panels already use it on phones. With 16px padding and a 12px crest no line is cut off at 360px or 375px. Given up: the panel's text sits 8px closer to its border on phones.

## #120 Error answers carry a stable code

- **Each error class holds its own `code` (trade-off).** Options: a `code` attribute on the exception class, or a table in `api/errors.py` beside the status codes. The attribute follows `InvalidLinkError.code`, keeps the code next to the sentence it names, and lets `WrongCurrentPasswordError` override its parent's. The service errors gained a `ServiceError` base class so the handler can read `code` with a type. Given up: the codes are spread over two files; `tests/unit/test_error_codes.py` lists them all and fails when one changes or two are equal.
- **`code` is a string in the OpenAPI schema, not an enum (trade-off).** Options: `str`, which the issue's contract names, or a `Literal` of every code, which would give the frontend a union type. A string needs no second list to keep in step with the classes. Given up: TypeScript does not catch a misspelled code.
- **A 422 is documented with the shape or shapes it can have (no trade-off, review round 1).** A validation answer has a list for `detail` and no `code`. The operations that can only fail validation document `ValidationErrorResponse`; those that a service can also refuse document it or `ErrorResponse`.
