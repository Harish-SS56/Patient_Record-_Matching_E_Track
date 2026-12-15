# Architecture

One PostgreSQL 17 database, one Python service, one small web UI. No external API is on the scoring path,
so the system works offline and gives the same answer for the same input.

```
 source files ──► adapters ──► normalise() ──► source_record (insert-only)
                                                    │
                    ┌───────────────────────────────┘
                    ▼
        blocking (8 SQL passes, indexed) ──► candidate_pair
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
```

## Decisions and why

| Decision | Reason |
|---|---|
| PostgreSQL is the only store | The brief grades schema, constraints, indexes and query plans. Blocking is expressed as indexed SQL, which is also what makes the online lookup fast (see `data-model/query_plans.md`). |
| `source_record` is insert-only (trigger rejects UPDATE/DELETE) | Raw evidence never changes. Everything derived (entities, links, scores) can be recomputed or corrected, and `link_history` keeps every change. |
| Source adapters, one `normalise()` | A new source is one small module that maps its columns to staged fields (see `runbook.md`, "Adding a fifth source"). Cleaning shared by all sources lives in one place and is unit-tested. |
| Multi-pass blocking (B1 to B8) | No single key survives all the noise types. The union reaches 99.4% recall on dev with a reduction ratio of 0.9998. Each pass exists because a measured group of missed pairs needed it (`evaluation/ablations.md`). |
| Gradient-boosted trees on hand-built pair features | Features carry the domain knowledge (nickname table, phonetic equality, swapped day and month, name frequency); trees handle missing values natively and capture interactions. Monotone constraints stop the model from learning absurd rules such as "a different phone makes a match more likely". |
| Isotonic calibration on a separate partition | The score is used as a probability by thresholds, the review band and the UI, so it has to behave like one. |
| Consistent clustering instead of transitive closure | Chaining A-B and B-C into one entity merges different people through a bridge record. Components with 3 or more records are re-checked with average linkage (UPGMA) using all pairwise scores. |
| Human verdicts are constraints, not labels | "Same" becomes a must-link and "different" a cannot-link in every later clustering run. Verdicts are stored in `review_decision`. |
| Incremental linker never merges two existing entities by itself | A wrong automatic merge is the expensive mistake. A new record joins the best entity only if it clearly beats the runner-up (margin 0.15); otherwise it gets its own entity and the pair is queued for review. |
| Advisory locks on blocking keys | Two copies of the same patient arriving at once cannot both create a new entity. |
| No leakage by construction | Only `truth.py` reads `data/truth`; a test fails if serving code imports it. Splits are entity-disjoint. The test partition is scored only with `--final`. |

## Code map

| Path | Role |
|---|---|
| `backend/db/migrations/` | SQL schema: core tables and constraints, blocking indexes, matching tables |
| `backend/src/linkage/sources/` | one adapter per source system |
| `normalize.py`, `lexicon.py` | shared cleaning, nickname and street-abbreviation tables |
| `blocking.py`, `matcher.py` | batch passes and the same logic for one probe record |
| `features.py`, `model.py`, `training.py` | features, model, calibration, thresholds |
| `cluster.py`, `batch.py`, `incremental.py` | clustering, batch write-out, online linking and human decisions |
| `evaluate.py`, `report.py`, `experiments.py`, `explain.py` | metrics, error analysis, ablations, EXPLAIN evidence |
| `api/` | FastAPI app and Pydantic schemas |
| `frontend/` | Vite + React + TypeScript + Tailwind + TanStack Query, client types generated from the OpenAPI document |
