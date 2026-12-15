# AI usage

Each member used AI coding tools for their own parts of the work. Who used what:

* **Harish** used **Claude Code** (Anthropic) for his parts: the PostgreSQL schema and migrations, the LightGBM pipeline, the FastAPI service, the React front end, the optional AI copilot and assistant, evaluation scripts, tests and documentation, and a first draft of the architecture plan, which the three of us read and agreed before building. It was the main tool of the project; the parts the other two members wrote are listed in the README ("Who built what") and in the git history.
* **Ankith** used **Antigravity** (Google DeepMind coding agent, Gemini) for his parts: fifth-source (`TELEHEALTH`) scaffolding, the `late-batch` incremental runner, the review-queue bridge fix, `DATA.md` post-normalisation SQL metrics, a pre-freeze audit and `docs/evaluation/lessons.md`.
* **Vidya Sravani** used **Antigravity** AI coding tools for hers: the nickname table and the normaliser edge-case tests.

The team chose the track, agreed the architecture and the build order, set the split rules and the evaluation protocol, and decided what to ship.

**What the tools did:** wrote first versions of code, SQL migrations, tests and documentation from our instructions; ran the pipeline and the
checks; produced the first version of each analysis. They did this for each member's own parts, not for the whole team.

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
(`claude-opus-5-5` by default, `claude-haiku-5-5` was compared) or, through an adapter for OpenAI-compatible APIs, a model
served by Groq (`openai/gpt-oss-120b`; added when the Claude API credit ran out), NVIDIA NIM, Hugging Face or any other
compatible server. Providers are tried in a fixed order and the next one takes over when one runs out of quota
(`docs/assistant.md`). It powers the reviewer copilot, the chat assistant and,
optionally, the proposal step of source onboarding. This is documented in `docs/assistant.md` and `docs/onboarding.md`.
The accuracy measurement was made with Claude only; the Groq path has not been measured, and the NVIDIA and Hugging Face
providers have so far only run against scripted servers, never live (no keys were available): `python -m linkage llm-check`
reports what works once a key is added.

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

## Where the agent was wrong while hardening the service and rebuilding the front end

1. **A push that turned the build red, twice.** The provider-chain commit changed how the language-model client is called and the
   scripted test doubles did not accept the new argument, so CI failed on that commit (the next commit fixed the doubles). Later the front-end rebuild passed `tsc` locally but failed in CI: the config and test
   files use `node:fs`, `node:path` and `__dirname`, `@types/node` was never declared, and a stray copy of it at the root of the
   drive let the local build through. It was found by reading the CI annotations and fixed by declaring the dependency; the fix was
   then checked with `npm ci`, the build and the tests in a copy outside that folder tree.
2. **A semantic-blocking experiment that compared the wrong sets.** The first report counted candidate pairs across all three
   partitions (about 176,000 pairs and a precision of 0.146) against the official dev figures (51,349 pairs, recall 0.9976).
   The mismatch was noticed when the baseline row did not reproduce the published numbers; the experiment now restricts both
   sides to the dev partition. The first draft of its report text also claimed more than the table showed and was rewritten from
   the numbers. The result stands: embeddings add recall only at a candidate cost the rules do not need, so they were not adopted.
   The same goes for the retrieval experiment: the hybrid search did not beat the plain lexical one, so the simpler one stays.
3. **A migration not applied to a database that was already there.** The first browser run failed to sign in with a server error
   (`relation "app_user" does not exist`) because the long-lived development database had not been migrated to the new schema.
   The service now checks the schema on `/health` and answers 503 with the command to run instead of failing later on a user.
4. **Colours that looked right and measured wrong.** A single colour ramp for the heat map left a band of mid tones where neither
   dark nor white text reaches the 4.5:1 contrast ratio, and two chart palettes failed the colour-blindness check (teal beside
   magenta; a teal that was too grey). The ramp was split in two and the palette was changed to one that passes the checker
   (`frontend/src/styles/tokens.test.ts` keeps the contrast and the chart colours from drifting).
5. **A path bug that only appears on Windows.** The single-page-app fallback worked in the tests on one path style and failed on
   the development machine because Starlette passes backslash paths there; the handler now normalises them and has a test.
6. **Claims about the code that were wrong when checked against it.** While updating the documentation, four statements written
   from memory did not survive a look at the code: that sign-in had no per-address rate limit (it has: 20 attempts in 5 minutes),
   that a locked account returns 429 (it returns 401), that four-digit postal codes are kept (they are dropped to missing) and
   that the admin role can do more than the reviewer role (it cannot yet). Each was corrected in the text.
7. **A test with an arithmetic slip.** The landing page works out how many record pairs a naive comparison would need
   (20,220 records give 204,414,090). The expected value typed into the test by hand was off by 9,000; the function was right and
   the test caught the agent's own arithmetic, not a bug in the page.
8. **Teammate-written pages with unsupported claims** (the agent's own review of Antigravity's lessons page). One example was
   filed under pairs that blocking never proposed although its score was above the link threshold; two percentages were quoted
   against the wrong denominator; and a "97.5% batch precision" appeared in no report. These were corrected against
   `error_analysis_dev.md`, and a second edit that left a commented-out copy of the page in the file was cleaned up.

## How output was checked

* Unit tests for normalisation, adapters, clustering, metrics and truth isolation; database tests for constraints, blocking
  and incremental linking; API tests for validation and the review round trip (`backend/tests`).
* The exact-match baseline (E0) reproduces the figure the data generator reports independently (F1 0.733), which validates the
  normaliser.
* Metrics are recomputed from labels by `evaluate.py`; the model never receives labels at serving time (`test_truth_isolation.py`).
* The assistant is tested with a scripted fake model (`tests/test_assistant.py`: SQL guard, every tool, the agent loop, caching, rate
  limit, error messages) and was run live on real questions; the UI was driven in a headless browser (match, review with the
  copilot, entity graph, chat streaming, all metrics views, narrow screen) and checked for console errors.
* The front end is checked by 59 unit tests (including contrast ratios computed from the stylesheet) and by 13 browser tests in
  real Chrome (CI runs them in Chromium against a fresh database): sign-in, every screen, the review decision, the entity graph,
  three screen widths with no horizontal overflow, and an accessibility scan (axe, WCAG 2.0/2.1 A and AA) on each screen.
* The preprocessing was audited by reading all 200,000 raw records through the adapters and the normaliser
  (`docs/evaluation/preprocessing_audit.md`), and over- and under-fitting was measured (`docs/evaluation/fit_diagnostics.md`).
* Claims in the documentation about the AI layer were checked against the code that implements them (event names, limits,
  defaults), and numbers were copied from the generated reports, not from memory.
