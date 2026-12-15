# Submission checklist

The brief's "Submission requirements" (ten items) and its "Production-grade expectations" checked against this repository.
Status as of 2026-12-15; rerun the commands in the last column before the freeze. **Open** items need a person, not code.

## The ten submission requirements

| # | Requirement | Status | How to check / what is left |
|---|---|---|---|
| 1 | Repository created from the starter template by 10:15, link submitted in the team form | **Open (person)** | This repository was created by the team, not from the organisers' template. Confirm on the day whether the template is mandatory and, if so, copy the template's files in. Submit the link in the form. |
| 2 | Commits from every member, each from their own GitHub account, throughout the day | **Partly** | `git shortlog -sne` lists three authors (Harish ss, Ankith, sravani) with 51, 13 and 3 commits at the time of writing. The third member has the fewest; everyone should commit real work in their own words. Commit history is read when individuals are shortlisted. |
| 3 | Predictions file for the sealed test set, one entity ID per record, in the template format | **Done, regenerate after any pipeline change** | Committed at `predictions/test_predictions.csv` (`40,555` rows, `15,399` predicted entities, columns `source,source_record_key,entity_id`, verified against `data/truth/split.csv` test keys with zero missing values). Re-generated independently on 2026-12-15 from the code at that time and compared as clusterings: identical. Compared again after the normaliser fixes of the same day, on a fresh database loaded with the new code: identical. Normalisation, blocking, features, the model or clustering changes make it stale: rerun `python -m linkage block --partition test && python -m linkage predict --partition test --final` at the final commit. The sealed set is the team's own test partition, split by household before any modelling (`data/truth/split.csv`); the brief asks for "your own sealed test set". Anyone can score the file with `python backend/experiments/score_predictions.py predictions/test_predictions.csv --partition test --final` (F1 0.9984, `docs/evaluation/test_score.json`). Check the column names against the organisers' template, which this repository was not created from. |
| 4 | Data and database scripts, runnable from the README with one command | **Done** | `data_generation/` (generator and split script with seed), `backend/db/migrations/` (schema and indexes), `python -m linkage load` (migrate, ingest, block, cluster). Fresh-clone check: `docker compose up --build` then `docker compose exec app python -m linkage load`. |
| 5 | docs/ folder: architecture, data model, API reference, evaluation and error analysis, runbook, known limitations, linked from the README | **Done** | `docs/architecture.md`, `docs/data-model/`, `docs/api.md` and `docs/api/`, `docs/evaluation/` (including `lessons.md`), `docs/runbook.md`, `docs/limitations.md`; the README has a table of them. AI-written docs were checked against the code (see `AI_USAGE.md`), and numbers in them come from `docs/evaluation/*.json`. |
| 6 | Production basics: pinned dependencies, `.env.example` without secrets, automated tests, health and version endpoints | **Done** | `backend/requirements.txt` (pinned), `frontend/package-lock.json`, `.env.example`, `python -m pytest backend/tests -q`, `cd backend && ruff check src tests experiments` (clean), `cd frontend && npm test` (59 tests; the backend suite has 287 including the predictions scorer) and `npm run e2e` (13 browser tests with an accessibility scan; CI runs them against a fresh database), `GET /health` and `GET /version` (commit SHA and model version). Verified `git log -p -S"sk-ant" --all`, `git log -p -S"gsk_" --all`, `neon.tech`, and `.env` history contain zero committed secrets. |
| 7 | Deployed URL (optional) | **Not done** | No hosted deployment. The Docker setup runs locally; a free tier deployment was not attempted. |
| 8 | README.md: approach, deployed URL, how to run, results on the dev set, known limitations, schema and index rationale with query plans, which member built which part | **Done** | All present; "Who built what" is in the README and is taken from the commit history. |
| 9 | AI_USAGE.md: which AI tools were used and 3 places where the agent was wrong and how the team caught it | **Done** | Updated `AI_USAGE.md` to name the coding agents/models used (`Claude Code` / Anthropic Claude, `Antigravity` / Google Gemini, plus hosted product models `claude-opus-5-5` / `openai/gpt-oss-120b`), with concrete agent errors caught and verified fixes. |
| 10 | DATA.md: data source and licence (or generation method), size, fields, known gaps, how the sealed test set was split | **Done** | `DATA.md`, including measured data quality per source. |

## Production-grade expectations (the brief's "core" list)

| Expectation | Status | Evidence |
|---|---|---|
| Validate inputs, handle messy or missing data and failures with clear errors, log decisions, parameterised queries only | Done | Pydantic request models, `normalise()` treats placeholders as missing (`evaluation/preprocessing_audit.md` runs it over all 200,000 raw records), 503 with a readable message when the language model is unavailable or the schema is behind, a request id and a JSON access log line on every call, bound parameters everywhere (`docs/data-model/schema.md`, "Parameterised SQL"); link decisions are written to `link_history`. |
| Authentication and roles | Done, off by default | Accounts, scrypt, short-lived tokens, lockout, viewer / reviewer / admin; see `docs/security.md`. Enable with `AUTH_REQUIRED=true` before any non-local deployment. |
| Fallbacks when an external service is unavailable | Done, partly unverified | The AI layer fails over along Anthropic, Groq, NVIDIA, Hugging Face and a custom endpoint, and every other feature works with none (`docs/assistant.md`). The NVIDIA and Hugging Face providers were tested against scripted servers only: run `python -m linkage llm-check` after adding their keys. |
| No keys or passwords in the repo or its history; configuration from environment variables with a committed `.env.example` | Done | `.env` is git-ignored and in `.dockerignore`. Rotate the Anthropic key and any shared database password after the event. |
| Pinned dependencies and one documented command to set up and run on a fresh clone | Done | `docker compose up --build`, then `docker compose exec app python -m linkage load`; `docs/runbook.md` for a local PostgreSQL. |
| Automated tests for the core logic and a smoke test of the API | Done | `backend/tests/` (matching rules, blocking, clustering, incremental linking, API smoke tests) and `frontend/src/**/*.test.*`. CI runs both. |
| Documented endpoints (OpenAPI), a health endpoint and a version endpoint | Done | `docs/api/openapi.json`, `/docs`, `/health`, `/version`. |
| README plus docs/ covering architecture, data model with index and partition rationale, API, evaluation and error analysis, runbook, known limitations; docs must match the code | Done | See item 5. `docs/data-model/schema.md` explains every index and why there is no partitioning. |
| Stretch: Dockerfile and compose, GitHub Actions running tests on every push | Done | `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml` runs `ruff check`, `pytest`, `npm test`, `npm run build` and the browser tests. |
| Stretch: deployed URL | Not done | See item 7. |

## Data rules

| Rule | Status | Evidence |
|---|---|---|
| Synthetic or public data only | Done | Seeded generator; `DATA.md`. Only synthetic records are ever sent to the language-model API. |
| Seal the test set first; commit the split script and seed; never tune on it | Done, with one caveat | `data_generation/synth/split.py`, seed in `DATA.md`; the sealed partition is read only with `--final`. The rehearsal test partition was scored once. Passes B10 and B11 were added after that; they were chosen on dev and noisy generated data, and the test numbers were deliberately not refreshed (`evaluation/README.md`). |
| Documented, messy, realistic data | Done | Noise tags, look-alikes, correlated "sloppy" records; its limits are in `DATA.md` and `docs/limitations.md`. |

## What the brief says is expected on the day

* A **fifth source with a different format and one extra field**, and a **late batch** linked without a re-run: both were
  prepared and rehearsed (`TELEHEALTH`, `python -m linkage late-batch`, `docs/runbook.md`).
* **One data-layer change** (a new field to store or a new query pattern): the fifth source's health ID (migration `0005`) and the
  postal-code index for blocking (`0006`) were each a new migration with no rewrite of existing tables.

## Last-hour list

1. `git pull`, then `python -m pytest backend/tests -q` and `cd frontend && npm test && npm run build`; with a server running, `npm run e2e`; and `python -m linkage llm-check` for the AI providers.
   Rotate every key that was ever pasted into a chat or shared (Anthropic, Groq, the database password).
2. Regenerate the predictions file (item 3) and commit it; check `git status` is clean and CI is green.
3. Read the README top to bottom once on the live repository page; fix anything that no longer matches the screen.
4. Confirm the last commit on `main` is before 18:00.
