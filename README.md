# Patient Record Matching (Track E)

Value Health AI/ML Hackathon 2027. Decide which records across several source systems describe the same person, link
them into entities, keep the links explainable, and let a reviewer fix the uncertain ones.

**Deployed URL:** https://patient-record-matching.vercel.app (API and UI on Vercel, data in Neon; sign-in is switched on, ask the team for a login). The repository is the submission and is what the URL serves; how it is hosted is in [`deploy/vercel/`](deploy/vercel/README.md). Everything also runs locally (Docker, or PostgreSQL 17 and Python 3.11), see below.

## Approach

* **Matching:** multi-pass blocking in indexed SQL (99.8% recall of true pairs, reduction ratio 0.9998), 40 pair features,
  LightGBM with monotone constraints and isotonic calibration, consistent clustering (average linkage inside components,
  human verdicts as constraints).
* **Service:** FastAPI with `/v1/match`, incremental linking (`/v1/records`), a review queue with reasons, sign-in with roles
  (viewer, reviewer, admin; off by default), request ids and JSON logs, `/health` (which also says when the database schema is
  behind) and `/version` (git SHA and model version).
* **Storage:** PostgreSQL 17. Raw records are insert-only; entities, links, scores and every link change are versioned.
* **UI:** a React + TypeScript + Tailwind single-page app served by the same process: a public landing page, sign-in, then match a
  record, review uncertain pairs with keyboard shortcuts, see an entity as a similarity graph, chat with the records assistant,
  and read the metrics (accuracy with confidence intervals, review workload, calibration, robustness, AI copilot). Colours are
  checked against WCAG AA by a test, and every screen passes an automated accessibility scan at phone, tablet and desktop widths.
* **AI layer (advisory, off the scoring path):** a reviewer copilot that gives a second opinion on uncertain pairs, a chat agent
  with nine read-only tools including retrieval over this repository's documentation, an MCP server exposing the same tools to
  any MCP client, and no-code onboarding of a new source. Needs one provider key (Anthropic, Gemini, Groq, NVIDIA or Hugging Face) and fails
  over to the next provider when one is out of quota; everything else works without it. See `docs/assistant.md` and `docs/onboarding.md`.

## Results

Development results (dev partition, pairwise): exact match F1 0.733 [0.723, 0.742], hand-tuned rules F1 0.964, model +
consistent clustering **F1 0.9986** [0.9979, 0.9992] (precision 0.9989, recall 0.9983), 95% intervals from a bootstrap over
households. On data generated with 3 times the noise the same model scores F1 0.9875 (blocking recall, 95.8%, is what degrades). On
the pairs the model is unsure about, a language-model second opinion is right 87% of the time against 64% for the model's
own score; it still does not beat leaving them alone when applied automatically, so it only advises. See `docs/evaluation/`.

Read the dev number with one caveat in mind: the name-frequency features were counted over all records, dev and test included, so
the dev F1 is slightly optimistic. Counting them from the training and calibration partitions only gives dev F1 0.9976, which is the
better guide to the sealed test (`docs/evaluation/fit_diagnostics.md`).

**Sealed test** (our own test partition of 40,555 records, split by household before any modelling, scored once on the committed
predictions after tuning had stopped): pairwise precision 0.9985, recall 0.9982, **F1 0.9984**
([`docs/evaluation/test_score.json`](docs/evaluation/test_score.json), [how it was produced](docs/evaluation/README.md#sealed-test-final-run)).

## Reproduce the evaluation

```
cd data_generation && python -m synth.generate && python -m synth.split       # regenerate the data and the split from the seed (optional: data/ is committed)
cd backend && python -m linkage evaluate --partition dev                    # dev report (database loaded as in docs/runbook.md)
python backend/experiments/score_predictions.py predictions/test_predictions.csv --partition test --final
                                                                            # scores the committed predictions, no database needed: F1 0.9984
```

The scoring script needs only Python and `data/truth/` (the ground truth, kept apart and used for evaluation only). On a dev
predictions file it reproduces the dev F1 above to four places. `python -m linkage predict --partition test --final` rewrites the
predictions file from the database. The split rule (household hash, seed 20261214) is in [`DATA.md`](DATA.md).

## Schema and index rationale

* **Raw records are insert-only; everything derived is versioned.** `source_record` keeps the untouched `raw` JSON beside the
  normalised columns; `record_entity_link` holds one current link per record (a partial unique index) and `link_history` is
  append-only, so every merge or move can be traced and undone. Constraints (date range, phone length, postal digits, 14-digit
  health id, `record_a < record_b` on pairs) reject bad data at the database, not only in Python.
* **Each blocking pass is built around one index** (`(family_dm, birth_year)`, `(given_dm, dob)`, `(phone10)`, `(member_suffix4)`
  and others, 9 secondary indexes in all), so a lookup for one record touches only the few rows that share a key. Query plans
  (`EXPLAIN ANALYZE`, 200,000 records): the online candidate lookup takes 5 to 9 ms with the indexes against 447 to 734 ms without
  (64x to 95x), nine index scans and no sequential scan ([`docs/data-model/query_plans.md`](docs/data-model/query_plans.md)).
* **No partitioning of `source_record`:** a probe uses every pass and each pass has its own key, so one partition key prunes
  only one pass, and a full load takes about three and a half minutes. We measured which true pairs a partition key would split
  and wrote down the cost ([`docs/data-model/schema.md`](docs/data-model/schema.md), "Partitioning: not used").

## Known limitations

The full list, with numbers, is in [`docs/limitations.md`](docs/limitations.md). The ones that matter most:

* The data is synthetic with independent noise per field; real registries have correlated errors, so treat 0.998 as an upper bound.
* Twins and look-alike relatives at one address are the main false merges; records with many missing fields are the main misses
  (blocking recall 99.8%, 95.8% at three times the noise). Both go to the review queue instead of being guessed.
* The name-frequency features were counted over all records, which makes the dev score about 0.001 optimistic (0.9976 without it).
* The shipped model was trained before blocking passes B10 and B11; it scores their pairs unchanged and a retrain would see them.
* The AI layer is advisory and was measured with one provider (Claude); the Gemini, Groq, NVIDIA and Hugging Face paths are not measured
  and the last two have not run live. A free-tier provider can run out of quota, and the app then works without it.
* Sign-in is off by default, the admin role has no extra powers yet, and nothing here is approved for real patient data.

## Run it

```
docker compose up --build        # UI + API on http://localhost:8000, database on localhost:5433
docker compose exec app python -m linkage load                  # ingest 200,000 records, block, cluster: about 3.5 minutes
```

`load` is `ingest --partitions`, `block` and `cluster` run in turn (each is also a command of its own, see `docs/runbook.md`).

The trained model ships in `backend/models` and is registered automatically on first start. Set `DB_PORT` or `APP_PORT` to
change the host ports (the database uses 5433 so it does not clash with a local PostgreSQL on 5432).

Without Docker, see `docs/runbook.md` (about 5 minutes with a local PostgreSQL 17).

**Sign-in and AI features.** Copy `.env.example` to `.env`. To require sign-in set `AUTH_REQUIRED=true`, `JWT_SECRET` and a first
administrator (`docs/runbook.md`, "Accounts and sign-in"). For the AI layer set any of `ANTHROPIC_API_KEY`, `GEMINI_API_KEY_1` (to `_5`), `GROQ_API_KEY`,
`NVIDIA_API_KEY` or `HF_TOKEN`; with more than one, a provider that runs out of quota hands over to the next, and
`python -m linkage llm-check` tests each. docker compose passes them through and keys are never committed or logged. The header
shows which provider answers; the Claude figures in `docs/assistant.md` were measured with Claude, not with the others. Without a
key the Review, Entity, Match and Metrics pages work as before and the assistant says it is off. Everything the language model
sees is synthetic; see `docs/limitations.md` before using real records.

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
├── frontend/             Vite + React + TypeScript + Tailwind app (landing page, sign-in, review UI), unit and browser tests
├── data/                 generated source files (raw/) and ground truth (truth/, evaluation only)
├── data_generation/      seeded generator for the synthetic data
├── docs/                 architecture, data model, API, AI layer, onboarding, evaluation, runbook, limitations
├── DATA.md               how the data was generated, its size, fields, gaps and split
├── AI_USAGE.md           how AI assistance was used and where it was wrong
├── docker-compose.yml  Dockerfile  .env.example  .mcp.json  .github/workflows/ci.yml
```

| Read this | For |
|---|---|
| [docs/architecture.md](docs/architecture.md) | how it works and why |
| [docs/data-model/schema.md](docs/data-model/schema.md), [query_plans.md](docs/data-model/query_plans.md) | tables, constraints, indexes, EXPLAIN ANALYZE evidence |
| [docs/api.md](docs/api.md), [docs/api/examples.md](docs/api/examples.md) | endpoints, roles, decision rule, sample requests |
| [docs/security.md](docs/security.md) | accounts, tokens, what is and is not protected |
| [docs/assistant.md](docs/assistant.md) | copilot, chat agent, documentation retrieval, MCP server, safety |
| [docs/onboarding.md](docs/onboarding.md) | adding a fifth source from a file, without writing an adapter |
| [docs/evaluation/](docs/evaluation/README.md) | metric, results with confidence intervals, ablations, error analysis, lessons, robustness, fit diagnostics, preprocessing audit |
| [docs/runbook.md](docs/runbook.md) | commands, and what to do when a fifth source or a late batch arrives |
| [docs/demo_script.md](docs/demo_script.md) | a 6-minute demo with the number to quote at each step |
| [docs/limitations.md](docs/limitations.md) | what this does not do |
| [DATA.md](DATA.md), [AI_USAGE.md](AI_USAGE.md), [docs/submission_checklist.md](docs/submission_checklist.md) | the data, the AI tools used and where they were wrong, the submission checklist |

## Who built what

Taken from the commit history (`git shortlog`, `git log --author=...`), so it can be checked. The three of us chose Track E, the
design and the data and split rules together. Each of us used AI coding tools for our own parts; `AI_USAGE.md` says which tools,
and three or more places where they were wrong.

| Member | Parts |
|---|---|
| Harish (Harish-SS56) | Set the architecture and build plan with the team, then built the core: schema and migrations, ingestion and the normaliser, blocking passes B1 to B8, B10 and B11, the 40 pair features, the LightGBM model and the consistent clustering, the evaluation (confidence intervals, ablations, robustness, fit diagnostics, preprocessing audit, the sealed-test scorer), the FastAPI service with incremental linking, sign-in and logging, the React front end from landing page to review screens, the optional AI layer, tests, CI, Docker, and most of the documentation. Reviewed and merged the teammates' work. |
| Ankith (Ankith1616) | The kickoff extension (the brief's fifth source and late batch): the TELEHEALTH adapter and its synthetic-data generator `data_generation/synth/kickoff.py`, blocking pass B9 on its health ID, the late-batch runner, review flags for high-score bridge pairs, and the `libgomp1` fix that made the Docker image start. Also eight live request examples (`docs/api/examples.md`), the plain-language lessons page (`docs/evaluation/lessons.md`), the sealed-test predictions file (`predictions/test_predictions.csv`), the pre-freeze checklist and his part of `AI_USAGE.md`. Two more pieces were reviewed but not merged: a street-abbreviation table (it left dev F1 unchanged) and a front-end redesign with component tests (replaced when the front end was rebuilt). |
| Vidya Sravani (vidyasravani2006) | The nickname and spelling-variant table: 283 additional name variants in `backend/src/linkage/lexicon.py` (it also fixed a duplicate dictionary key that had dropped two nicknames); the normaliser edge-case tests (names, phones, postal codes, birth dates), whose failing cases exposed three real gaps that were then fixed; wording fixes to the lessons page. |

## Tests

```
TEST_DATABASE_URL=postgresql://user:pass@localhost:5432/linkage_test python -m pytest backend/tests -q
cd frontend && npm test && npm run build         # unit tests, type-check, production build
cd frontend && npm run e2e                        # browser tests against a running server, see docs/runbook.md
```

Never commit API keys. Keep them in a local `.env`, which is git-ignored.
