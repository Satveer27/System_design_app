# FPL Analytics

A free, non-commercial website for Fantasy Premier League managers: player and club analytics,
Plans built on a drag-and-drop pitch, shareable tier lists and, in phase 2, machine-learning
predictions with a public scorecard of how they performed. Data comes from FPL's unofficial API
(see `docs/adr/0001-use-the-unofficial-fpl-api.md`).

## Phases
- **Phase 1, data and analytics:** pipeline, analytics pages, Plans, tier lists, favourites,
  accounts. FPL's own expected points are saved before every deadline from the start.
- **Phase 2, ML:** match and stat predictors, points calculator, team of the week, scorecard,
  model history.
- **After launch:** challenger points model, live gameweek page, collaborative editing,
  mini-league roast.
Work only on the phase your issue belongs to.

## Repo layout
- `backend/`: FastAPI API. Has its own CLAUDE.md.
- `pipeline/`: Airflow jobs that load FPL data (and, in phase 2, train and predict). Rules are in
  `backend/CLAUDE.md`.
- `frontend/`: React + TypeScript site. Has its own CLAUDE.md.
- `docs/adr/`: decisions. `GLOSSARY.md`: domain terms. Read both before planning.
- `scripts/`: workflow tools (`agent_done.py`, `evidence.py`).

## Architecture
- FPL API → raw responses in S3 → clean tables in PostgreSQL (RDS in production) → API → site.
- Airflow on an Oracle server runs the hourly sync, which also saves the pre-deadline snapshot,
  and the post-gameweek job.
- The website only reads stored data. It never calls FPL, except to import a manager's squad.
- Production: site on Vercel at the root domain, API at `api.` on the Oracle server behind Caddy.

## Commands
Not set up yet: the first tickets create them. Expected:
- Start local services: `docker compose up -d db redis`
- Backend: `cd backend && uv run uvicorn app.main:app --port $API_PORT`
- Backend checks: `cd backend && uv run pytest && uv run ruff check . && uv run mypy .`
- Frontend: `cd frontend && pnpm dev --port $WEB_PORT`
- Frontend checks: `cd frontend && pnpm lint && pnpm tsc --noEmit && pnpm build`
- Issues/PRs: use `gh` (`gh issue view N`, `gh pr create`)
- Git hooks (once per clone): `uv tool install pre-commit && pre-commit install`. Never skip them.

Ports, DB name and Redis DB come from the slot's `.env`. Never hardcode them.
Load it into the shell before running a server: `set -a; source .env; set +a`

## CI
`.github/workflows/ci.yml` runs on every pull request and on pushes to `main`:

| Job | Checks |
|---|---|
| `backend` | `ruff check`, `ruff format --check`, `mypy`, `bandit -r app`, `pytest` (with PostgreSQL and Redis), `docker build` of the API image |
| `pipeline` | `ruff check`, `ruff format --check`, `mypy`, `bandit -r dags tasks scripts ml`, `pytest` (with PostgreSQL), DAG import check in the built Airflow image |
| `model-versions` | pull requests that change `pipeline/ml/`, `pipeline/uv.lock`, `compare_versions.py` or `upload_history.py`: `python -m scripts.compare_versions --previous-active`, which fails if a compared Model Version no longer gives its recorded RMSE or a newly activated one does not pass; the table goes to the job summary |
| `frontend` | lint, `tsc --noEmit`, production build |
| `semgrep` | Semgrep `p/default` on the whole repository; any finding fails |
| `gitleaks` | secret scan of the Git history |
| `changes` | pushes to `main` only: outputs whether the push changed a deployed path |
| `deploy` | pushes to `main` that changed a file under `backend/`, `pipeline/` or `deploy/`, or `.github/workflows/ci.yml`, after every check job passes (skipped otherwise): deploys the commit to the server and requests `/api/health` (see `README.md`) |

Actions are pinned to commit SHAs.

## Non-negotiables
- Work on exactly one issue. Its acceptance criteria and API contract are the spec.
- Write tests first. A response shape in the issue must have a test proving it.
- Never merge, never push to main, never commit secrets.
- Only work on issues labelled `migrate` if you hold the migration lock.
- If something is unclear, comment on the issue and stop. Don't guess.
- HARD RULE: commit messages never include a `Co-Authored-By` line for Claude or any AI.
- HARD RULE: never add "Generated with Claude Code" or any other AI attribution to commits,
  pull requests, issues, comments or code.
- HARD RULE: code must be readable by a human reviewer: clear names, small focused functions,
  the simplest structure that works, existing patterns reused, no dead code, no needless
  abstraction or cleverness. Bloated or unreadable code is rejected even if it works.
- HARD RULE: comments only say what the code does or how it works: short, stated as fact.
  Never justify a decision, give your reasons, argue that code is correct or safe, or describe a
  change: a made-up reason can mislead a reviewer. Remove such comments from code you touch.
  Reasons go in the PR description or an ADR. Tool directives such as `noqa` or `nosemgrep` may
  stay, without prose.

## Measuring improvements
This project is a portfolio piece, so improvements are recorded with numbers. When a change is
meant to make something faster, smaller or more reliable (an index, a query, a cache, a bundle
size, test coverage), measure it before and after with the same method (for example
`EXPLAIN ANALYZE` on the same data). Add an entry to `METRICS.md` in the format given there, and
put the same figures and the method in the PR description. Only record numbers you measured in
this session.

## Recording design decisions
This project is a portfolio piece, so design decisions are kept for interviews. When a change makes
a real design choice (a data model, an index, a cache, a library, an API shape, an error policy), write it
down in the same PR; a one-line change with no alternative needs no record.
- **Where:** an entry in `design_decision.md` at the repo root, newest last, headed by the issue number
  and title. A decision big enough to need its own page may also get an ADR in `docs/adr/`.
- **Classify each decision:**
  - **Trade-off:** at least two real options, and choosing one gives something up. Name the options,
    what each costs, why this one won, and what is given up.
  - **No trade-off:** one clearly better or required option (a library constraint, a rule from an
    ADR, a bug). Say so in one line; do not invent alternatives.
- Only record alternatives you actually considered and facts you checked. Numbers follow the
  "Measuring improvements" rule. Reasons go here and in ADRs, never in code comments.
- Read the existing ADRs first and do not contradict one without saying so.

## Honesty rules
- Only report output from commands you actually ran in this session. Paste it
  verbatim. If you didn't run something, write "not run".
- Never claim tests pass, a bug is fixed, or a feature works without having run
  the check that proves it.
- Before using a function, class, endpoint or library API, confirm it exists by
  reading the code or the installed package's docs. Don't write code against an
  API you assume exists.
- Never add a dependency you haven't confirmed exists on PyPI/npm; justify each
  new dependency in the PR.
- If you're unsure, say so and ask on the issue. "I don't know" beats a guess.

## Agent skills

### Issue tracker
Issues and specs live in GitHub Issues. External PRs are not a request surface.
See `docs/agents/issue-tracker.md`.

### Triage labels
State labels, `backend`/`frontend` routing, a `migrate` lock and a two-attempt
review loop. See `docs/agents/triage-labels.md`.

### Domain docs
Domain terms are in `GLOSSARY.md`, and decisions in `docs/adr/`. Use glossary
terms exactly in code, tests and issues.
