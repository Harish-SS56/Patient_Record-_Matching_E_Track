# AI usage

AI coding agents were used throughout this project, working in the repository under the team's direction:

* **Claude Code** (Anthropic Claude) — primary architecture, PostgreSQL schema/migrations, LightGBM pipeline, FastAPI service, React UI, AI copilot/assistant, evaluation scripts, and tests.
* **Antigravity** (Google DeepMind coding agent, Gemini) — kickoff fifth-source (`TELEHEALTH`) scaffolding, `late-batch` incremental runner, review-queue bridge fix, `DATA.md` post-normalisation SQL metrics, pre-freeze audit, and `docs/evaluation/lessons.md`.

The team chose the track, the architecture, the split rules, and the evaluation protocol, and reviewed every change and metric produced.

**What the agent did:** wrote most of the code, the SQL migrations, the tests and the documentation; ran the pipeline and the
checks; produced the first version of each analysis.

**What the team did:** decided what to build and in what order, defined the data and split rules, read the evaluation numbers and
error analysis, and decided what to ship.

**What is not AI-generated:** the synthetic data is produced by the seeded generator in `data_generation/`; every metric in
`docs/evaluation/` comes from running the code in this repository, not from the agent's memory.

## Three places the agent was wrong

1. **A database feature that does not exist the way it assumed.** The first design of the `birth_md` generated column used
   `to_char(dob, 'MMDD')`. PostgreSQL only allows `IMMUTABLE` functions in generated columns and `to_char` on a date is
   `STABLE`, so the migration would have failed. Fixed by building the string from `EXTRACT(MONTH ...)` and
   `EXTRACT(DAY ...)` with `lpad`, which are immutable.
2. **A feature that was different at training time and at serving time.** The `block_passes` feature originally read the
   `passes` bit mask stored in `candidate_pair`. That value exists for batch pairs but not for a record that is only being
   matched through the API, nor for pairs re-scored inside clustering, so the model would have seen a different distribution
   online than in training. Fixed by computing the feature from the two records themselves (`features._pair`), the same way in
   every code path; `tests/test_api.py` and `tests/test_incremental.py` exercise the online path.
3. **A statistic computed on one column and looked up in another.** The name-frequency table was first built from the
   canonical given name (nicknames folded together) but looked up with the raw given name, so frequencies for nickname
   spellings such as "mike" were missing while "michael" was counted. The feature then said something different for the same
   person depending on spelling. Fixed by counting and looking up the same normalised column (`NameStats.from_db`).

Other mistakes caught the same way (by running the code, not by reading it): the trigram blocking pass proposed pairs in both
directions and PostgreSQL rejected the upsert ("ON CONFLICT DO UPDATE command cannot affect row a second time"); the first
definition of the review band used the 1st percentile of true-pair scores and produced an empty band; the first review
"reasons" were dominated by bookkeeping features, so they were rewritten to aggregate per topic (name, date of birth, phone,
address, member number) and to hide context features.

## Where the agent was wrong while building the AI layer

These were found by running the code, the tests or a browser against it, not by reading the diff.

1. **An API that had been renamed.** The MCP server was first written against `mcp.server.fastmcp.FastMCP`, the interface the
   agent remembered. The installed `mcp` 2.3.0 has `mcp.server.mcpserver.MCPServer`, and the client objects use snake_case
   (`is_error`, `input_schema`). Fixed by reading the installed package; `requirements.in` pins the version.
2. **A dependency install that damaged the environment.** Installing the data generator's pinned requirements into the backend
   virtual environment downgraded numpy and pandas. The generator now has its own environment.
3. **A React effect that crashed the page.** `useEffect(() => ref.current?.scrollIntoView(), [x])` returns the value of an
   expression, which React treats as a cleanup function ("destroy_ is not a function") when the component unmounts. It only
   showed after asking the copilot and then leaving the Review tab, in a headless-browser run. All four effects now have block
   bodies.
4. **A heuristic that looked right and was not.** On the demo file the first proposal missed the masked insurance column
   (`INS_REF`) and silently ignored every column it did not understand. Fixed with more synonyms and a "columns not used"
   warning, because a silently dropped column is worse than a wrong guess that is shown.
5. **A default chosen before it was measured.** The copilot was first designed to show the matching model's score to the
   language model and to use the cheap model. The experiment on the dev review band reversed both choices: the blind variant
   was as good or better, and the larger model was far more accurate (87% against 67%). Defaults were changed to the measured
   best, and a test that depended on the old default was updated.
6. **A report that hid a failure.** When the API credit ran out in the middle of the experiment, 39 requests failed with an
   HTTP 400 that looked like a bug in the request. The first report computed the row from whatever had finished and showed it
   as complete. The report now marks incomplete rows and the experiment is resumable from its cache.
7. **A leakage guard doing its job.** The new adjudication module reads labels to score the copilot; the truth-isolation test
   failed until it was added, on purpose, to the short list of evaluation-only modules. The assistant itself stays under the guard.
8. **Charts that were wrong although they rendered.** The precision-recall curve was a flat line (nearly all points above
   0.99), the calibration plot drew a line through three distinct values, and labels were truncated. Fixed after looking at
   screenshots: zoomed axes with round ticks, dots instead of a line, wrapped labels, and a "show as a table" option on every chart.
9. **Slow first call.** The first structured-output request for a new schema took about 25 s, later ones 2 to 8 s. The agent
   measured it instead of assuming, and the API now sends one throw-away request at start-up so a reviewer's first click is not slow.

## Where the agent was wrong while merging the teammates' work and improving blocking

1. **A rule written from one example, then measured.** A fix for the "John Smith returns a confident match" case was first
   going to be a pair-level rule in the batch pipeline too. Measuring on dev showed 97.5% of confident pairs without any strong
   field are in fact the same person, so the rule would have hurt; it was kept to the online probe and the incremental linker only.
2. **An evaluation command that overwrote committed reports.** `evaluate` writes into `docs/evaluation/` by default; a run on a
   scratch noisy dataset replaced the real dev report. Found with `git status` before committing; the file was restored and later
   runs use `--out-dir`.
3. **Numbers from a stale database.** The dev database had been loaded before the extra name variants were merged, so a first
   "before and after" comparison mixed two normaliser versions. The published numbers come from a fresh load of all 200,000
   records on the final code.
4. **A claim in a checklist with no document behind it.** The first draft of `docs/submission_checklist.md` said the data-model doc
   explains why there is no partitioning. A search found no such text. The rationale was then measured (which true pairs a
   partition key would split) and written into `docs/data-model/schema.md`.
5. **A test that asserted the wrong equality.** The first test for the new pass compared the online and batch pass masks for
   equality; the online matcher also sets the trigram-rescue bit that batch only sets for records nothing else reached. The test
   now asserts the pair is proposed for the same reason (the pass's own bit), which is the property that matters.
6. **High-score ambiguous bridges hidden by the review-band filter.** `incremental.link_record` returned `review_with` for bridges
   above `t_link`, but `GET /v1/review/queue` originally filtered strictly to `t_review_low <= score < t_review_high` (`< 0.90`),
   silently omitting any bridge scoring `>= 0.90`. Persisting `needs_review` and `review_reason` on `candidate_pair` (migration `0005`)
   ensures flagged bridges appear at the top of the review queue regardless of score, verified by `tests/test_api.py`.
7. **Missing `libgomp1` runtime library in slim Docker builds.** `python:3.11-slim` does not ship `libgomp.so.1`, causing
   `uvicorn` to crash on startup when importing `lightgbm`. Caught by checking `docker compose logs app` and fixed by installing
   `libgomp1` in `Dockerfile`.

## The product uses a language model

Separate from the coding agent above, the running system can call a hosted language model: Anthropic's Claude
(`claude-opus-5-5` by default, `claude-haiku-5-5` was compared) or, through an adapter, a model served by Groq
(`openai/gpt-oss-120b`; added when the Claude API credit ran out). It powers the reviewer copilot, the chat assistant and,
optionally, the proposal step of source onboarding. This is documented in `docs/assistant.md` and `docs/onboarding.md`.
The accuracy measurement was made with Claude only; the Groq path has not been measured.

* It is **never on the scoring path**: predictions, thresholds and every number in `docs/evaluation/results_*.json` come from the
  LightGBM model and clustering, which need no API.
* It only **advises**: it cannot change an entity. Every write that changes an entity is a human decision.
* It was **measured** before being trusted (`docs/evaluation/llm_adjudication.md`): better than the model on uncertain pairs,
  but not good enough to apply automatically, which is why it stays advisory.
* It only ever saw **synthetic data**. Record text is passed as data with an instruction to ignore instructions inside it,
  and the key lives in a git-ignored `.env`.
* Its tests use a scripted fake model and a scripted transport for the Groq adapter, so the test suite needs no key.

## Where the agent was wrong while adding the Groq provider

1. **A retry on one path only.** The first version of the adapter retried rate-limited requests for the one-shot structured call
   but not for the streaming chat call. The first live chat question failed on the per-minute token limit. Both paths now share
   the same wait logic, and a test covers the streaming case.
2. **Waiting out a limit that does not end.** The retry logic first treated every 429 alike. A daily limit has a reset time in
   hours, so waiting would hang the request; the adapter now waits only when the hint is short and otherwise says the daily
   limit is used up.
3. **A report labelled for one provider.** The adjudication report hard-coded the Claude model names. With a second provider
   it would have overwritten the Claude results; it now picks variants per provider and writes `llm_adjudication_groq.*`.
4. **Green tests, broken container.** The adapter imports `httpx`, which was installed in the development environment (the
   tests need it) but only listed in `requirements-dev.txt`, so the unit tests passed and the first Docker build failed on the
   first copilot call with `ModuleNotFoundError`. Found by calling the rebuilt container, not by the tests. `httpx` is now a
   pinned runtime dependency and `tests/test_requirements.py` fails if the code imports any package that `requirements.txt`
   does not pin.

## How output was checked

* Unit tests for normalisation, adapters, clustering, metrics and truth isolation; database tests for constraints, blocking
  and incremental linking; API tests for validation and the review round trip (`backend/tests`).
* The exact-match baseline (E0) reproduces the figure the data generator reports independently (F1 0.733), which validates the
  normaliser.
* Metrics are recomputed from labels by `evaluate.py`; the model never receives labels at serving time (`test_truth_isolation.py`).
* The assistant is tested with a scripted fake model (`tests/test_assistant.py`: SQL guard, every tool, the agent loop, caching, rate
  limit, error messages) and was run live on real questions; the UI was driven in a headless browser (match, review with the
  copilot, entity graph, chat streaming, all metrics views, narrow screen) and checked for console errors.
* Claims in the documentation about the AI layer were checked against the code that implements them (event names, limits,
  defaults), and numbers were copied from the generated reports, not from memory.
