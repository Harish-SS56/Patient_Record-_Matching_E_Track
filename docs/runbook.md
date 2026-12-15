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

UI: `cd frontend && npm ci && npm run build` (the API serves `frontend/dist`), or `npm run dev` for hot reload on :5173.

Tests: `TEST_DATABASE_URL=postgresql://... python -m pytest backend/tests` (the test database is wiped on every test).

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

## AI layer

Set `ANTHROPIC_API_KEY` (Claude) or `GROQ_API_KEY` (Groq) in `.env` (or the environment; with Docker, in the shell or `.env` next
to `docker-compose.yml`, which passes both through). `GET /v1/assistant/status` and the "AI" pill in the header show whether it
is on and which provider answers. Optional settings:

| Variable | Default | Meaning |
|---|---|---|
| `LLM_PROVIDER` | auto | `anthropic` or `groq`; auto = Anthropic when its key is set, else Groq when only a Groq key is set |
| `COPILOT_MODEL` | `claude-opus-5-5` (Groq: `openai/gpt-oss-120b`) | model for the pair second opinion (the Claude default was chosen by the experiment) |
| `COPILOT_EFFORT` | `medium` | `low`, `medium` or `high` |
| `AGENT_MODEL` | `claude-opus-5-5` (Groq: `openai/gpt-oss-120b`) | model for the chat assistant |
| `AGENT_MAX_ROUNDS` | `8` | tool rounds per question |
| `ASSISTANT_RATE_PER_MIN` | `30` | language-model calls per minute, all clients together |
| `SOURCES_DIR` | `backend/sources.d` | where declarative source specs are stored |
| `API_TOKEN` | unset | when set, every `/v1` call needs it as `X-API-Key` or `Authorization: Bearer`; `/health`, `/version`, `/docs` and the UI files stay open and the UI asks for the token once per browser session |
| `READONLY_DATABASE_URL` | unset | connection string of a SELECT-only role (`backend/db/readonly_role.sql`); the SQL tool uses it when set |

MCP: `python -m linkage mcp` (stdio), configured for Claude Code by `.mcp.json`; see `assistant.md`. If a call fails with
"no credit left" or "key rejected", the message comes straight from the API response: fix the key or the balance, nothing
needs restarting. Suggestions that were already made stay visible in the review queue without a key; new ones need it.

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
