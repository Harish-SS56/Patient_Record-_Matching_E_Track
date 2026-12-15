# Architecture

One PostgreSQL 17 database, one Python service, one small web UI. No external API is on the scoring path,
so the system works offline and gives the same answer for the same input. An optional AI layer (below) advises humans
and never changes an entity.

```
 source files ──► adapters ──► normalise() ──► source_record (insert-only)
                                                    │
                    ┌───────────────────────────────┘
                    ▼
        blocking (11 SQL passes, indexed) ──► candidate_pair
                    │
                    ▼
        40 pair features ──► LightGBM ──► isotonic calibration ──► score in [0, 1]
                    │
                    ▼
        consistent clustering (components + average linkage, human verdicts as constraints)
                    │
                    ▼
        entity + record_entity_link (score, model version, history)
                    ▲
   FastAPI:  /v1/match   /v1/records (incremental link)   /v1/review/*   /health  /version
                    ▲
        React review UI (served by the same process)

 AI layer (optional, advisory; needs ANTHROPIC_API_KEY or GROQ_API_KEY):
   Review page ─► /v1/assistant/suggest ─► copilot ───────────┐
   Assistant   ─► /v1/assistant/chat ────► agent loop ────────┼─► 9 read-only tools ─► same PostgreSQL
   MCP clients ─► python -m linkage mcp ──────────────────────┘     (records, entities, pairs, queue, SQL, docs search)
   new source file ─► onboard-source ─► declarative spec ─► link-source ─► incremental linker
```

## Decisions and why

| Decision | Reason |
|---|---|
| PostgreSQL is the only store | The brief grades schema, constraints, indexes and query plans. Blocking is expressed as indexed SQL, which is also what makes the online lookup fast (see `data-model/query_plans.md`). |
| `source_record` is insert-only (trigger rejects UPDATE/DELETE) | Raw evidence never changes. Everything derived (entities, links, scores) can be recomputed or corrected, and `link_history` keeps every change. |
| Source adapters, one `normalise()` | A new source is one small module that maps its columns to staged fields (see `runbook.md`, "Adding a fifth source"). Cleaning shared by all sources lives in one place and is unit-tested. |
| Multi-pass blocking (B1 to B11) | No single key survives all the noise types. The union reaches 99.8% recall on dev with a reduction ratio of 0.9998. Each pass exists because a measured group of missed pairs needed it (`evaluation/ablations.md`); the last two, which pair an exact birth date or postal code with a loose name match, were added after measuring what is missed under three times the noise (`evaluation/blocking_passes.md`). |
| Gradient-boosted trees on hand-built pair features | Features carry the domain knowledge (nickname table, phonetic equality, swapped day and month, name frequency); trees handle missing values natively and capture interactions. Monotone constraints stop the model from learning absurd rules such as "a different phone makes a match more likely". |
| Isotonic calibration on a separate partition | The score is used as a probability by thresholds, the review band and the UI, so it has to behave like one. |
| Consistent clustering instead of transitive closure | Chaining A-B and B-C into one entity merges different people through a bridge record. Components with 3 or more records are re-checked with average linkage (UPGMA) using all pairwise scores. |
| Human verdicts are constraints, not labels | "Same" becomes a must-link and "different" a cannot-link in every later clustering run. Verdicts are stored in `review_decision`. |
| Incremental linker never merges two existing entities by itself | A wrong automatic merge is the expensive mistake. A new record joins the best entity only if it clearly beats the runner-up (margin 0.15); otherwise it gets its own entity and the pair is queued for review. |
| A record needs a strong identifier to be linked | A name, even a rare one, cannot show that two records are the same person. A probe or new record with no date of birth, phone, member number, health id or street address is capped at `review` (`matcher.is_sparse`) and is never attached automatically. Measured on dev: the same gap in a *stored* record affects 0.3% of candidate pairs and 97.5% of the confident ones are right, so batch clustering is left alone. |
| Advisory locks on blocking keys | Two copies of the same patient arriving at once cannot both create a new entity. |
| No leakage by construction | Only the evaluation modules read `data/truth` (an allow-list in `tests/test_truth_isolation.py`); a test fails if serving code or `assistant/` reads it. Splits are entity-disjoint. The test partition is scored only with `--final`. |
| The language model stays off the scoring path | Scores must be reproducible and free of an external dependency. The copilot is measured separately (`evaluation/llm_adjudication.md`): it is right far more often than the model on uncertain pairs, but applying its verdicts automatically does not improve F1, so it advises a human. |
| One tool set for the chat agent and the MCP server | `assistant/tools.py` defines nine tools once; the agent loop and `mcp_server.py` both use them, so what is tested is what is exposed. Tools are read-only except `propose_decision`, which stores a suggestion row. |
| Retrieval over the documentation lives in PostgreSQL | Weighted full-text search over about 200 heading-sized chunks, trigram fallback, no embeddings and no second service. The corpus is small and technical, exact terms work, and the ranking is inspectable. |
| Free-form SQL for analytics is guarded, not trusted | One `SELECT`, read-only transaction, 4 s timeout, 50 rows, forbidden keywords. A deployment should add a read-only database role as the real boundary. |
| Sources are data, not only code | A `SourceSpec` JSON (column mapping, name layout, date format, sex codes, address layout) builds an adapter; the proposal is checked on the whole file and reviewed by a human before `--write` (`onboarding.md`). The built-in adapters stay as plain modules. |

## Code map

| Path | Role |
|---|---|
| `backend/db/migrations/` | SQL schema: core tables and constraints, blocking indexes, matching tables, assistant tables (`doc_chunk`, `assistant_suggestion`) |
| `backend/src/linkage/sources/` | one adapter per source system |
| `normalize.py`, `lexicon.py` | shared cleaning, nickname and street-abbreviation tables |
| `blocking.py`, `matcher.py` | batch passes and the same logic for one probe record |
| `features.py`, `model.py`, `training.py` | features, model, calibration, thresholds |
| `cluster.py`, `batch.py`, `incremental.py` | clustering, batch write-out, online linking and human decisions |
| `evaluate.py`, `report.py`, `experiments.py`, `explain.py` | metrics (with block bootstrap intervals), curves, error analysis, ablations, EXPLAIN evidence |
| `robustness.py`, `data_generation/synth/stress.py` | evaluation on harder generated data (more noise, more look-alikes) |
| `review.py`, `stats.py` | review queue with reasons and cached suggestions; counts for the overview and the assistant |
| `assistant/` | `llm.py` client and error messages, `copilot.py` structured pair verdict, `agent.py` streaming tool loop, `tools.py` the nine tools and SQL guard, `docs_index.py` documentation retrieval, `context.py` record views for prompts |
| `adjudication.py` | offline experiment: copilot against ground truth on dev (`assistant-eval`) |
| `mcp_server.py` | MCP server over the same tools |
| `sources/declarative.py`, `onboarding.py` | spec-driven adapters; profile, propose, check and register a new source |
| `sources/telehealth.py`, `late_batch.py`, `data_generation/synth/kickoff.py` | the prepared fifth source (tab-delimited, day-first dates, an ABHA health ID matched by blocking pass B9), the late-batch linker that compares incremental linking with a full re-cluster, and the generator of its synthetic data |
| `api/` | FastAPI app and Pydantic schemas; `api/assistant.py` for stats, pair and graph views and the assistant endpoints |
| `frontend/` | Vite + React + TypeScript + Tailwind + TanStack Query, client types generated from the OpenAPI document; hand-written SVG charts with no chart library |
