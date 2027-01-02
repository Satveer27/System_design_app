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

### 2027-01-02: time of a walk-forward comparison of Model Versions (#149)
- **Before:** 163 and 172 s to predict 8 gameweeks one after another
- **After:** 64 and 60 s to predict the same 8 gameweeks with 4 workers
- **Method:** `time.time()` around `ml.comparison.predict_gameweek` for v1 on gameweeks 20 to 27 of 2025-26, as a list and with `joblib.Parallel(n_jobs=4)`, 2 runs each, on the public datasets up to gameweek 18 of 2026-27, on the dev machine (16 processors, x86)
- **Change:** `walk_forward` predicts gameweeks in parallel, one worker per processor

### 2027-01-01: peak memory of the weekly `train` task (#139)
- **Before:** no figure: the task is new
- **After:** 578 MiB peak resident memory of the process (574, 576 and 578 MiB in 3 runs), of which 246 to 247 MiB is in use after the imports and before training starts; one run took 46 to 61 s
- **Method:** `resource.getrusage(RUSAGE_SELF).ru_maxrss` at the end of a throwaway script that calls `tasks.weekly_model.train` once, in a new `python` process in a container of the `fpl-airflow` image (built from `pipeline/Dockerfile`) with this branch's `tasks`, `ml` and `app` mounted. The history was the 96,705 rows of `pipeline/tests/fixtures/ml/history.csv.gz` (2023-24 to gameweek 15 of 2026-27), uploaded to a `motoserver/moto:5.2.6` S3 emulator as 3 season files and 15 gameweek files; the model was saved to the emulator and the training run written to the slot's PostgreSQL, then rolled back. The script replaced `check_gameweek` with one that always trains. On the dev machine (x86), 3 runs. The Airflow task runner's own memory is not included
- **Change:** the `weekly_model` DAG's `train` task reads the whole history from S3, trains Model Version v1 and saves it

### 2026-12-27: time to give a double gameweek's fixtures one average (#135)
- **Before:** 9.299 s for one call
- **After:** 0.036 s for one call, with identical output
- **Method:** `time.perf_counter()` around `transform(lambda values: values.iloc[0])` and `transform("first", skipna=False)` on the same grouped series: the previous minutes of the 96,705 rows of `pipeline/tests/fixtures/ml/history.csv.gz`, grouped by player, season and gameweek; one run each on the dev machine
- **Change:** `first_of_gameweek` uses pandas' built-in instead of a Python function per player and gameweek

### 2026-12-06: Airflow scheduler memory (#18)
- **Before:** 382 MiB idle and 729 MiB after four DAG runs, with Airflow's default `[core] parallelism` of 32
- **After:** 251 MiB idle and 434 MiB after the same four DAG runs, with parallelism 4
- **Method:** `docker stats --no-stream` on the scheduler container of the local Airflow stack built from `pipeline/Dockerfile`, 3 samples 5 seconds apart (the largest is given); idle is 60 seconds after the container was recreated, then `hourly_sync`, `post_gameweek`, `clean_email_tokens` and `clean_unverified_accounts` were triggered once each and all succeeded before the second reading. On the dev machine (x86), one run per setting
- **Change:** production sets `AIRFLOW__CORE__PARALLELISM` to 4

### 2026-12-05: memory per password hash (#94)
- **Before:** 63.3 MiB of peak working set added by one argon2 hash (argon2-cffi defaults, `t=3`, `m=64 MiB`, `p=4`); 74.7 ms per hash
- **After:** 0.03 MiB added by one bcrypt hash (cost 12, the library default); 206.4 ms per hash
- **Method:** a throwaway script hashed one password in a fresh Python process and read `PeakWorkingSetSize` from `K32GetProcessMemoryInfo` before and after, 3 runs each, same figure every run; time is the mean of 10 hashes with `time.perf_counter()`, on the dev machine
- **Change:** passwords are hashed with bcrypt instead of argon2; memory falls, CPU time per hash rises

### 2026-12-04: FPL requests by the scheduled jobs, and how often prices are loaded (#86)
- **Before:** 4 requests in an hour when every job runs (`daily_sync` 2, `pre_deadline` 1, `post_gameweek` 1); by the schedules (1 daily run, 24 + 24 hourly runs) that is 50 a day. `players` was loaded by 1 run a day
- **After:** 2 requests per hourly run (`hourly_sync` 2, `post_gameweek` 0); by the schedule that is 48 a day. `players` is loaded by 24 runs a day
- **Method:** a throwaway pytest that replaced `app.fpl.client.fetch` with a counter serving the saved real responses, ran each job's steps once with no fixture started, and printed the calls per job; run once on `origin/main` and once on this branch. The daily totals are the per-run counts times the DAG schedules, not a count over a day. `live` and `element-summary` requests for fixtures in play are unchanged and not counted
- **Change:** one hourly job loads clubs, gameweeks, players and fixtures and saves the pre-deadline snapshot; the daily sync is removed and `post_gameweek` reads the stored fixtures

### 2026-12-04: players list and top queries (#66)
- **Before:** median 0.514 to 0.893 ms per query (list: 0.769 / 0.817 / 0.893 ms sorted by total_points / form / price; top MID: 0.514 / 0.542 / 0.631 ms; price filter + total_points sort: 0.850 ms); plan `Seq Scan` + `Sort`
- **After:** median 0.139 to 0.183 ms (list: 0.161 / 0.183 / 0.149 ms; top MID: 0.183 / 0.154 / 0.139 ms; price filter: 0.151 ms); plan `Index Scan` on the new index, no `Sort`
- **Method:** `EXPLAIN (ANALYZE, FORMAT JSON)` "Execution Time" of the exact SQL the list and top services build, 30 runs each, median, after `ANALYZE players`, on the 675 players of `tests/fixtures/bootstrap_static.json` in the slot's local PostgreSQL
- **Change:** three indexes on `players (total_points DESC NULLS LAST, id)`, `(form ...)`, `(price ...)`

### 2026-12-03: event-loop time per email send (#32)
- **Before:** median 271.5 ms per send (min 260.6, max 583.1) spent opening an `httpx.AsyncClient`, blocking the event loop
- **After:** 0 client openings per send; one client is opened at startup
- **Method:** `time.perf_counter()` around `async with httpx.AsyncClient(timeout=10.0): pass` (what the old sender ran per send), 20 runs in one process on the dev machine; the new sender reuses the lifespan client and opens none per send
- **Change:** the Resend sender uses one shared client from the app's lifespan instead of a new client per send
