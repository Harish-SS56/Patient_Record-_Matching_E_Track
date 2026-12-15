# Patient Record Matching (Track E)

Value Health AI/ML Hackathon 2027. Decide which records across several source systems describe the same person, link
them into entities, keep the links explainable, and let a reviewer fix the uncertain ones.

* **Matching:** multi-pass blocking in indexed SQL (99.8% recall of true pairs, reduction ratio 0.9998), 40 pair features,
  LightGBM with monotone constraints and isotonic calibration, consistent clustering (average linkage inside components,
  human verdicts as constraints).
* **Service:** FastAPI with `/v1/match`, incremental linking (`/v1/records`), a review queue with reasons, `/health` and
  `/version` (git SHA and model version).
* **Storage:** PostgreSQL 17. Raw records are insert-only; entities, links, scores and every link change are versioned.
* **UI:** React application served by the same process: match a record, review uncertain pairs with keyboard shortcuts, see an
  entity as a similarity graph, chat with the records assistant, and read the metrics (accuracy with confidence intervals,
  review workload, calibration, robustness, AI copilot).
* **AI layer (advisory, off the scoring path):** a reviewer copilot that gives a second opinion on uncertain pairs, a chat agent
  with nine read-only tools including retrieval over this repository's documentation, an MCP server exposing the same tools to
  any MCP client, and no-code onboarding of a new source. Needs `ANTHROPIC_API_KEY` or `GROQ_API_KEY`; everything else works without it.
  See `docs/assistant.md` and `docs/onboarding.md`.

Development results (dev partition, pairwise): exact match F1 0.733 [0.723, 0.742], hand-tuned rules F1 0.964, model +
consistent clustering **F1 0.9986** [0.9979, 0.9992] (precision 0.9989, recall 0.9983), 95% intervals from a bootstrap over
households. On data generated with 3 times the noise the same model scores F1 0.9875 (blocking recall, 95.8%, is what degrades). On
the pairs the model is unsure about, a language-model second opinion is right 87% of the time against 64% for the model's
own score; it still does not beat leaving them alone when applied automatically, so it only advises. See `docs/evaluation/`.

## Run it

```
docker compose up --build        # UI + API on http://localhost:8000, database on localhost:5433
docker compose exec app python -m linkage load                  # ingest 200,000 records, block, cluster: about 3.5 minutes
```

`load` is `ingest --partitions`, `block` and `cluster` run in turn (each is also a command of its own, see `docs/runbook.md`).

The trained model ships in `backend/models` and is registered automatically on first start. Set `DB_PORT` or `APP_PORT` to
change the host ports (the database uses 5433 so it does not clash with a local PostgreSQL on 5432).

Without Docker, see `docs/runbook.md` (about 5 minutes with a local PostgreSQL 17).

**AI features.** Copy `.env.example` to `.env` and set `ANTHROPIC_API_KEY` (Claude) or `GROQ_API_KEY` (Groq, with
`LLM_PROVIDER=groq` if both are set); docker compose passes them through and the key is never committed or logged. The header
shows an "AI assistant on (provider)" indicator when one is set; the Claude figures in `docs/assistant.md` were measured with Claude,
not with Groq. Without a key the Review, Entity, Match and Metrics
pages work as before and the assistant says it is off. Everything the language model sees is synthetic; see
`docs/limitations.md` before using real records.

```
python -m linkage mcp                        # MCP server (stdio); .mcp.json at the repository root wires it into Claude Code
python -m linkage onboard-source FILE --code LAB    # propose and check a mapping for a new source file (dry run)
python -m linkage robustness                 # evaluate on noisier generated data
python -m linkage assistant-eval             # measure the copilot against ground truth on dev (needs a key)
python -m linkage warm-suggestions           # store second opinions for the top of the review queue, once, ahead of a demo (needs a key and credit)
```

## Repository

```
.
├── backend/              Python package `linkage`, SQL migrations, tests, committed model artifact
├── frontend/             Vite + React + TypeScript review UI
├── data/                 generated source files (raw/) and ground truth (truth/, evaluation only)
├── data_generation/      seeded generator for the synthetic data
├── docs/                 architecture, data model, API, AI layer, onboarding, evaluation, runbook, limitations
├── DATA.md               how the data was generated, its size, fields, gaps and split
├── AI_USAGE.md           how AI assistance was used and where it was wrong
├── docker-compose.yml  Dockerfile  .env.example  .mcp.json  .github/workflows/ci.yml
```

| Read this | For |
|---|---|
| `docs/architecture.md` | how it works and why |
| `docs/data-model/schema.md`, `query_plans.md` | tables, constraints, indexes, EXPLAIN ANALYZE evidence |
| `docs/api.md` | endpoints and decision rule |
| `docs/assistant.md` | copilot, chat agent, documentation retrieval, MCP server, safety |
| `docs/onboarding.md` | adding a fifth source from a file, without writing an adapter |
| `docs/evaluation/` | metric, results with confidence intervals, ablations, error analysis, robustness, copilot experiment |
| `docs/runbook.md` | commands, and what to do when a fifth source or a late batch arrives |
| `docs/demo_script.md` | a 6-minute demo with the number to quote at each step |
| `docs/limitations.md` | what this does not do |

## Who built what

From the commit history (`git shortlog`), so it can be checked. Most of the system was built by Harish with an AI coding agent
(`AI_USAGE.md` says what the agent did and where it was wrong); the other two members contributed these pieces.

| Member | Parts |
|---|---|
| Harish | everything not listed below: schema and migrations, ingestion and the normaliser, blocking, features, model, clustering and evaluation, the API, the review UI, the AI layer, tests, documentation, the Docker and CI setup |
| Ankith | the fifth source (TELEHEALTH adapter, its synthetic-data generator `data_generation/synth/kickoff.py`), blocking pass B9 on its health ID, the late-batch runner, review flags for high-score bridge pairs, `docs/api/examples.md` |
| Vidya Sravani | the nickname and spelling-variant table: 283 additional name variants in `backend/src/linkage/lexicon.py` |

## Tests

```
TEST_DATABASE_URL=postgresql://user:pass@localhost:5432/linkage_test python -m pytest backend/tests -q
```

Never commit API keys. Keep them in a local `.env`, which is git-ignored.
