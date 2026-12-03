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

### 2026-12-03: event-loop time per email send (#32)
- **Before:** median 271.5 ms per send (min 260.6, max 583.1) spent opening an `httpx.AsyncClient`, blocking the event loop
- **After:** 0 client openings per send; one client is opened at startup
- **Method:** `time.perf_counter()` around `async with httpx.AsyncClient(timeout=10.0): pass` (what the old sender ran per send), 20 runs in one process on the dev machine; the new sender reuses the lifespan client and opens none per send
- **Change:** the Resend sender uses one shared client from the app's lifespan instead of a new client per send
