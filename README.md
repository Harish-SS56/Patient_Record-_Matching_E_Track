# Patient Record Matching (Track E)

Value Health AI/ML Hackathon 2027. Decide which records across several source systems describe the same person, link
them into entities, keep the links explainable, and let a reviewer fix the uncertain ones.

* **Matching:** multi-pass blocking in indexed SQL (99.4% recall of true pairs, reduction ratio 0.9998), 40 pair features,
  LightGBM with monotone constraints and isotonic calibration, consistent clustering (average linkage inside components,
  human verdicts as constraints).
* **Service:** FastAPI with `/v1/match`, incremental linking (`/v1/records`), a review queue with reasons, `/health` and
  `/version` (git SHA and model version).
* **Storage:** PostgreSQL 17. Raw records are insert-only; entities, links, scores and every link change are versioned.
* **UI:** React review application served by the same process.

Development results (dev partition, pairwise): exact match F1 0.733, hand-tuned rules F1 0.964, model + consistent clustering
**F1 0.998** (precision 0.999, recall 0.997). See `docs/evaluation/`.

## Run it

```
docker compose up --build        # UI + API on http://localhost:8000, database on localhost:5433
docker compose exec app python -m linkage ingest --partitions   # 200,000 records, about 12 s
docker compose exec app python -m linkage block                 # candidate pairs, about 90 s
docker compose exec app python -m linkage cluster               # entities and links, about 90 s
```

The trained model ships in `backend/models` and is registered automatically on first start. Set `DB_PORT` or `APP_PORT` to
change the host ports (the database uses 5433 so it does not clash with a local PostgreSQL on 5432).

Without Docker, see `docs/runbook.md` (about 5 minutes with a local PostgreSQL 17).

## Repository

```
.
├── backend/              Python package `linkage`, SQL migrations, tests, committed model artifact
├── frontend/             Vite + React + TypeScript review UI
├── data/                 generated source files (raw/) and ground truth (truth/, evaluation only)
├── data_generation/      seeded generator for the synthetic data
├── docs/                 architecture, data model, API, evaluation, runbook, limitations
├── DATA.md               how the data was generated, its size, fields, gaps and split
├── AI_USAGE.md           how AI assistance was used and where it was wrong
├── docker-compose.yml  Dockerfile  .env.example  .github/workflows/ci.yml
```

| Read this | For |
|---|---|
| `docs/architecture.md` | how it works and why |
| `docs/data-model/schema.md`, `query_plans.md` | tables, constraints, indexes, EXPLAIN ANALYZE evidence |
| `docs/api.md` | endpoints and decision rule |
| `docs/evaluation/` | metric, results, ablations, error analysis |
| `docs/runbook.md` | commands, and what to do when a fifth source or a late batch arrives |
| `docs/limitations.md` | what this does not do |

## Tests

```
TEST_DATABASE_URL=postgresql://user:pass@localhost:5432/linkage_test python -m pytest backend/tests -q
```

Never commit API keys. Keep them in a local `.env`, which is git-ignored.
