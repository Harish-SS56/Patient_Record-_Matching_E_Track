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
`docker compose exec app python -m linkage ingest --partitions`, `... block`, `... cluster`. Verified end to end on 2026-12-15:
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
```

## On the day: the three expected changes

**1. A fifth source with another format and an extra field.**
Implemented as `TELEHEALTH` (`backend/src/linkage/sources/telehealth.py`, tab-delimited `telehealth.tsv`, `DD.MM.YYYY` DOB, `abha_id` extra field) and registered via `backend/db/migrations/0004_kickoff_source_and_index.sql`. Generate the synthetic kickoff dataset with:
```
cd data_generation && python -m synth.kickoff --out ../data
```

**2. A late batch linked without re-running everything.**
Run the CLI late-batch linker (or call `POST /v1/records` per record) against existing entities:
```
python -m linkage late-batch --source TELEHEALTH --partitions --partition dev --evaluate --out docs/evaluation/late_batch_dev.json
```
Each record is blocked against the stored records through the indexes, scored, and attached to the best entity, or given a new one; existing entities are never merged automatically. Ambiguous bridges (including high-score bridges) are flagged with `needs_review = true` on `candidate_pair` so they appear in `/v1/review/queue`.

**3. A data-layer change** (new column, new constraint, new index): write a new numbered file in `backend/db/migrations/` (see `0004_kickoff_source_and_index.sql`); `python -m linkage migrate` applies each file once, in order, in a transaction. Never edit an applied migration, and re-run `python -m linkage explain` to refresh `docs/data-model/query_plans.md`.

## Retraining

`python -m linkage train` rebuilds features for `train`, `calib`, `dev`, fits, calibrates, picks thresholds on dev, saves the
artifact, registers a `model_version` and makes it active. `python -m linkage cluster` then rewrites entities and links with
the new model; the old links are kept with `is_current = false`.
