# Metrics

Measured improvements, newest first. Agents add an entry here whenever a change is meant to make
something faster, smaller or more reliable. Every figure comes from a measurement run in that
session; nothing is estimated.

## Entry format

### <date>: <what improved> (#<issue>)
- **Before:** <figure and unit>
- **After:** <figure and unit>
- **Method:** <command or query, the data it ran on, how many runs>
- **Change:** <one line on what was changed>

## Entries

### 2026-12-04: FPL requests by the scheduled jobs, and how often prices are loaded (#86)
- **Before:** 4 requests in an hour when every job runs (`daily_sync` 2, `pre_deadline` 1, `post_gameweek` 1); by the schedules (1 daily run, 24 + 24 hourly runs) that is 50 a day. `players` was loaded by 1 run a day
- **After:** 2 requests per hourly run (`hourly_sync` 2, `post_gameweek` 0); by the schedule that is 48 a day. `players` is loaded by 24 runs a day
- **Method:** a throwaway pytest that replaced `app.fpl.client.fetch` with a counter serving the saved real responses, ran each job's steps once with no fixture started, and printed the calls per job; run once on `origin/main` and once on this branch. The daily totals are the per-run counts times the DAG schedules, not a count over a day. `live` and `element-summary` requests for fixtures in play are unchanged and not counted
- **Change:** one hourly job loads clubs, gameweeks, players and fixtures and saves the pre-deadline snapshot; the daily sync is removed and `post_gameweek` reads the stored fixtures

### 2026-12-03: event-loop time per email send (#32)
- **Before:** median 271.5 ms per send (min 260.6, max 583.1) spent opening an `httpx.AsyncClient`, blocking the event loop
- **After:** 0 client openings per send; one client is opened at startup
- **Method:** `time.perf_counter()` around `async with httpx.AsyncClient(timeout=10.0): pass` (what the old sender ran per send), 20 runs in one process on the dev machine; the new sender reuses the lifespan client and opens none per send
- **Change:** the Resend sender uses one shared client from the app's lifespan instead of a new client per send
