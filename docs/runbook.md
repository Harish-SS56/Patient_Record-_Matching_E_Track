# Runbook

## First run (about 5 minutes, no Docker needed)

```
python -m venv .venv && . .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r backend/requirements-dev.txt && pip install --no-deps -e backend
cp .env.example .env                                     # set DATABASE_URL to a PostgreSQL 17 database
cd backend
python -m linkage migrate                                # schema, constraints, indexes
python -m linkage ingest --partitions                    # 200,000 records in about 10 s
for p in train calib dev test; do python -m linkage block --partition $p; done
python -m linkage train                                  # features, LightGBM, calibration, thresholds (about 1 min)
python -m linkage cluster                                # all partitions: entities and links into the database
python -m linkage serve                                  # http://127.0.0.1:8000  (/docs for the API)
```

The trained model (`backend/models/<name>/`, about 1.5 MB) is committed and is registered and activated automatically the first
time it is needed, so `cluster` and `serve` work on a fresh database without `train`. `block` and `cluster` without
`--partition` process the whole database (measured in the container: 1.69 M candidate pairs, 76,451 entities, about 3 minutes in
total). The per-partition loop above is for the rehearsal evaluation, where train, calib, dev and test must stay separate.

Docker: `docker compose up --build` (database on host port 5433, app on 8000), then
`docker compose exec app python -m linkage load` (ingest with partitions, block and cluster in one command; refuses to run on a
database that already holds records). Verified end to end on 2026-12-15:
migrations run on start, the model registers itself, the UI is served from the same container. `docker compose down -v`
removes the containers and the database volume.

UI: `cd frontend && npm ci && npm run build` (the API serves `frontend/dist`, including deep links such as `/app/review`), or
`npm run dev` for hot reload on :5173 (it proxies `/v1`, `/health` and `/version` to :8000).

Tests:
```
TEST_DATABASE_URL=postgresql://... python -m pytest backend/tests -q     # the test database is wiped on every test
cd backend && ruff check src tests experiments
cd frontend && npm test && npm run build                                   # unit tests, then type-check + production build
# browser tests (sign-in, every screen, accessibility scan): start the API with sign-in required, then
AUTH_REQUIRED=1 JWT_SECRET=<32+ random characters> BOOTSTRAP_ADMIN_USERNAME=admin BOOTSTRAP_ADMIN_PASSWORD=<password> python -m linkage serve --port 8010
cd frontend && npx playwright install chromium && E2E_USER=admin E2E_PASSWORD=<password> npm run e2e   # E2E_CHANNEL=chrome uses an installed Chrome
```
The browser tests also run in CI against a fresh database. `GET /health` answers 503 and says `run python -m linkage migrate` when
the database is behind the code, so a stale schema shows up at once instead of as errors on the first login.

## Reports

```
python -m linkage evaluate --partition dev      # docs/evaluation/results_dev.json + error_analysis_dev.md
python -m linkage experiments                   # docs/evaluation/ablations.md
python -m linkage explain                       # docs/data-model/query_plans.md
python -m linkage predict --partition test --final   # predictions/test_predictions.csv (sealed test, once)
python -m linkage openapi                       # docs/api/openapi.json
python -m linkage robustness                    # docs/evaluation/robustness.{md,json}: harder generated data, retrained vs shipped model
python -m linkage assistant-eval                # docs/evaluation/llm_adjudication.{md,json}; needs a provider key, cached, resumable (Groq: writes llm_adjudication_groq.*)
```

## Configuration

Everything is read from the environment (a git-ignored `.env` at the repository root works; with Docker, in the shell or in a
`.env` next to `docker-compose.yml`). Nothing here is needed for the matching pipeline except `DATABASE_URL`.

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | local PostgreSQL | PostgreSQL 17 connection string |
| `DB_POOL_MAX` | `10` | connections in the API's pool |
| `LOG_LEVEL`, `LOG_FORMAT` | `INFO`, `json` | `LOG_FORMAT=text` for readable local logs; every request logs its `X-Request-ID`, status and duration |
| `CORS_ORIGINS` | the Vite dev server | comma-separated origins allowed to call the API from a browser, needed only when the UI is hosted elsewhere |
| `AUTH_REQUIRED` | off | `true` makes every `/v1` call need a signed-in user (see "Accounts" below) |
| `JWT_SECRET` | none | 32+ random characters signing the access tokens; the server refuses to start with sign-in required and neither a secret nor `API_TOKEN` |
| `JWT_TTL_MINUTES` | `480` | how long a sign-in lasts |
| `BOOTSTRAP_ADMIN_USERNAME`, `BOOTSTRAP_ADMIN_PASSWORD` | none | create the first administrator at start-up if it does not exist |
| `API_TOKEN` | none | a single shared token for `/v1` (also accepted as `X-API-Key`); a simpler alternative to accounts |
| `ANTHROPIC_API_KEY`, `GEMINI_API_KEY_1` to `_5`, `GROQ_API_KEY`, `NVIDIA_API_KEY`, `HF_TOKEN` | none | AI providers, tried in this order when more than one is set (see `assistant.md`) |
| `LLM_PROVIDER`, `LLM_PROVIDERS` | auto | put one provider first, or fix the whole list |
| `<NAME>_MODEL`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` | provider defaults | choose models; point at any OpenAI-compatible server |
| `COPILOT_MODEL`, `COPILOT_EFFORT`, `AGENT_MODEL`, `AGENT_MAX_ROUNDS` | first provider's model, `medium`, same, `8` | copilot and chat settings |
| `ASSISTANT_RATE_PER_MIN` | `30` | language-model calls per minute, all clients together |
| `SOURCES_DIR` | `backend/sources.d` | where declarative source specs are stored |
| `READONLY_DATABASE_URL` | none | connection string of a SELECT-only role (`backend/db/readonly_role.sql`); the SQL tool uses it when set |
| `VITE_API_BASE` | empty (same origin) | build-time address of the API when the UI is hosted apart from it |

`GET /v1/assistant/status` and the "AI" pill in the header show whether the assistant is on and which provider answers;
`python -m linkage llm-check` tests every configured provider. If a call fails with "no credit left", "daily limit" or "key
rejected", the message comes straight from the API response: fix the key or the balance, nothing needs restarting, and the next
provider in the chain answers meanwhile. Suggestions that were already made stay visible in the review queue without a key.

MCP: `python -m linkage mcp` (stdio), configured for Claude Code by `.mcp.json`; see `assistant.md`.

## Accounts and sign-in

With neither `AUTH_REQUIRED` nor `API_TOKEN` set the API is open, which is right on a laptop and nowhere else. To require sign-in:

```
python -c "import secrets; print(secrets.token_urlsafe(48))"       # use the output as JWT_SECRET
AUTH_REQUIRED=true JWT_SECRET=... BOOTSTRAP_ADMIN_USERNAME=admin BOOTSTRAP_ADMIN_PASSWORD=... python -m linkage serve
python -m linkage create-user alice --role reviewer                # prompts for a password; --reset changes it
```

Roles: `viewer` can read everything, `reviewer` can also add records and record decisions, `admin` can do the same today (the role is
reserved for account management, which is still a command-line step). The decision history records the signed-in user as the reviewer. Five wrong passwords lock an account for fifteen
minutes. `docs/security.md` lists what is and is not protected.

## Hosting the UI apart from the API

The default is one process: the API serves the built UI. To host the UI on a static host (for example Vercel) and the API
elsewhere: build the UI with `VITE_API_BASE=https://your-api.example.com npm run build`, set `CORS_ORIGINS=https://your-ui.example.com`
on the API, require sign-in, and have the static host send every path that is not a file to `index.html`. The API needs a host
that runs a long-lived Python process and reaches PostgreSQL (a serverless function is a poor fit for the connection pool and the
streaming chat); the migrations are applied on start by the container's command, or by running `python -m linkage migrate`.

## On the day: the three expected changes

**1. A fifth source with another format and an extra field.**
*Without code* (about a minute, see `onboarding.md`): `python -m linkage onboard-source FILE --code NAME` prints a proposed
mapping and the checks (add `--no-llm` to keep the file on the machine); fix the JSON if needed and pass it back with
`--spec`; `--write` saves `backend/sources.d/NAME.json` and registers the source; `python -m linkage link-source NAME --dir DIR`
then links its rows through the incremental linker, or put the file in `data/raw/` and run `ingest`, `block`, `cluster` for a
full re-link. An extra column that no field uses stays in `source_record.raw`, and the check says so.

*With code, when the format needs logic a mapping cannot express:* add `backend/src/linkage/sources/<name>.py` with a
`parse(row)` function and an `ADAPTER = SourceAdapter(...)`, register it in `sources/__init__.py`, add a row to `source_system`
in a new migration (the next number after `0005_...sql`), and add one sample row to `backend/tests/test_sources.py`.
If the extra field should be used by the model, add a column in the same migration and a feature in `features.py`.
Then `ingest`, `block`, `cluster`.

*Worked example of the code path:* `TELEHEALTH` (`sources/telehealth.py`: tab-delimited `telehealth.tsv`, `DD.MM.YYYY` dates, an extra `abha_id` field stored as `external_health_id`, matched by blocking pass B9), registered by `0005_kickoff_source_and_index.sql`. Generate its synthetic data with `cd data_generation && python -m synth.kickoff --out ../data`.

**2. A late batch linked without re-running everything.**
`python -m linkage late-batch --source TELEHEALTH --partitions --partition dev --evaluate --out docs/evaluation/late_batch_dev.json` for the prepared fifth source (it also compares the incremental links with a full re-cluster), `python -m linkage link-source NAME` for a source onboarded without code, or `POST /v1/records` for each record (or call `incremental.link_record` in a loop). Each record is blocked against the stored records through the indexes, scored, and attached to the best entity, or given a new one; existing entities are never merged automatically. Ambiguous bridges, including high-score ones, are flagged `needs_review` on `candidate_pair` and appear first in the review queue with their reason.

**3. A data-layer change** (new column, new constraint, new index): write a new numbered file in `backend/db/migrations/` (see `0005_kickoff_source_and_index.sql`); `python -m linkage migrate` applies each file once, in order, in a transaction. Never edit an applied migration, and re-run `python -m linkage explain` to refresh `docs/data-model/query_plans.md`.

## Retraining

`python -m linkage train` rebuilds features for `train`, `calib`, `dev`, fits, calibrates, picks thresholds on dev, saves the
artifact, registers a `model_version` and makes it active. `python -m linkage cluster` then rewrites entities and links with
the new model; the old links are kept with `is_current = false`.
