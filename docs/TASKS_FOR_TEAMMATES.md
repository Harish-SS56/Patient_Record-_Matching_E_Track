# Tasks for the two teammates

The core pipeline is built and tested. These are small, self-contained pieces that do not need to understand the whole
system. Each one says which file to touch, what "done" means, and how to check it. Pick one, do it in a branch, open a pull
request, and ask for a review before merging into `main`.

**Rules for everyone**

* Do not commit `.env` or any key. Do not commit files larger than 1 MB.
* Run the tests before you push: `cd backend && python -m pytest tests -q` (needs the test database, see `docs/runbook.md`).
* Write your commit messages in your own words and under your own name.
* If an AI tool (for example Antigravity) writes code for you, read it before you commit it, and note in `AI_USAGE.md` one
  place where it was wrong or needed fixing.

## Status (updated 2026-12-15)

| Card | Status |
|---|---|
| T1 nickname table | done by Vidya Sravani, merged (PR #3): 283 more name variants. Dev F1 is unchanged (0.9982, blocking recall 0.9939); it also fixed a duplicate `stephanie` key that had dropped "steph" and "stephie" |
| T3 lessons page | written by Ankith (`docs/evaluation/lessons.md`); claims that the reports did not support were corrected, and a duplicated commented-out copy left by a later edit was removed |
| T8 normaliser edge cases | done by Vidya Sravani, merged: `backend/tests/test_normalize.py`. Her tests exposed three real gaps (letters such as ø and ß were dropped, a phone extension or an Indian leading 0 made the number invalid); they were marked as known limits, then fixed in `normalize.py` after `docs/evaluation/preprocessing_audit.md` showed that none of them occurs in the 200,000 records, so the data and the trained model are unaffected |
| T5 UI polish | superseded twice: first by the reworked UI (keyboard shortcuts, filters, toast, graph, charts, assistant), then by the current rebuild (landing page, sign-in, design system, routed app, accessibility and responsive checks in a real browser). Ankith's separate redesign was not used; the team keeps one UI |
| T9 demo script | `docs/demo_script.md`, updated for the current screens (landing page, sign-in, menu names); whoever presents should still rehearse it once and fix what does not match the screen |
| T4 sample requests | done by Ankith, merged: `docs/api/examples.md` (8 requests, one clearly wrong result called out) |
| Fifth source + late batch (the brief's expected on-the-day change) | done by Ankith, merged: TELEHEALTH source with an ABHA health ID, blocking pass B9, `late-batch` command, flagged review pairs (migration `0005`) |
| T2 street abbreviations | Ankith's table was measured: dev F1 unchanged (0.9982), so it was not merged; it changes address normalisation after the model was trained. Safe to revisit with a retrain |
| T6 frontend tests | the tests written for the discarded UI were not merged; a new set for the current code is in (`frontend/src/**/*.test.*`, 59 tests, run by `npm test` and in CI), plus 13 browser tests with an accessibility scan (`frontend/e2e`, `npm run e2e`, also in CI) |
| T7 data quality in DATA.md | done: measured tables with the SQL that reproduces them ("Measured after normalisation") |
| T10 submission checklist | done: `docs/submission_checklist.md`, with what is still open for a person |
| New, optional | read `docs/assistant.md` and try three questions on the Assistant tab; write down one answer that was wrong or unhelpful in `AI_USAGE.md` |

## Task cards

### T1. Extend the nickname and spelling-variant table (30 to 45 min, no database needed)
*File:* `backend/src/linkage/lexicon.py` (the groups near the top).
Add at least 40 more groups of given-name variants, mainly Indian names and transliterations (Mohammed / Muhammad / Mohd,
Krishna / Krishnan, Sunita / Suneeta, Lakshmi / Laxmi) and common English diminutives not yet listed. Each group is a list of
strings that mean the same person.
*Done when:* `python -m pytest backend/tests/test_normalize.py -q` passes and you added one test per ten groups, in the same style
as `test_nicknames_share_a_canonical_form`.
*Do not:* put two different names (for example Ann and Anna) in one group unless they really are used interchangeably.

### T2. Street and address abbreviation table (30 min)
*File:* `backend/src/linkage/lexicon.py` (`STREET_CANON`) and `backend/tests/test_normalize.py`.
Add abbreviations used in the data (`Rd`, `Cir`, `Mtwy`, `Pkwy`, `Blvd`, `Marg`, `Zila`, ...). Look at `data/raw/*.csv` with
a spreadsheet or `head` to see which ones occur.
*Done when:* new test cases in `test_clean_street_expands_abbreviations_and_drops_units` pass.

### T3. Review the dev error analysis and write the "what we learned" page (45 min, no code)
*Files:* read `docs/evaluation/error_analysis_dev.md` and `docs/evaluation/ablations.md`; write
`docs/evaluation/lessons.md` (one page).
Say, in plain language: which kinds of record pairs the system gets wrong, whether you think the cause is the data or the model,
and the three changes you would try next, in order. Use at least three concrete examples from the examples listed in the analysis.
*Done when:* a reader who has not seen the code could explain the system's weaknesses after reading your page.

### T4. A sample-request collection for the demo (30 min)
*File:* `docs/api/examples.md`.
Using `http://localhost:8000/docs`, try the match endpoint with 8 different records (a nickname, a typo, swapped names, a missing
birth date, a stranger, ...), paste each request and the top result, and say whether the decision looks right.
*Done when:* 8 examples are documented, with one clearly wrong or surprising result called out.

### T5. UI polish (60 to 90 min)
*Files:* `frontend/src/pages/*.tsx`, `frontend/src/ui/*.tsx`.
Pick up to three: show a "no results" illustration on empty states; add keyboard shortcuts on the review page (`S` same, `D`
different, `U` unsure); add a filter on the review page by source system; make the match form remember the last search;
show a confirmation toast after a decision. Keep the colours accessible (text plus colour, not colour alone).
*Done when:* `cd frontend && npm run build` succeeds and you checked the page in a browser at 1280 px and 390 px width.

### T6. Frontend component tests (60 min)
*Files:* new `frontend/src/**/*.test.tsx`; add `vitest` and `@testing-library/react` to `frontend/package.json`.
Test `CompareTable` (a differing field is highlighted, a missing field is marked) and `Reasons` (positive and negative effects are
labelled). Add `npm test` to `.github/workflows/ci.yml`.
*Done when:* CI passes with the new tests.

### T7. Data quality notes for DATA.md (45 min)
*File:* `DATA.md`.
Run `python -m linkage ingest` on a scratch database, then use SQL to measure, per source: the share of missing values per
column after normalisation, the number of placeholder values removed (dob 1900-01-01, phone 0000000000, address UNKNOWN), and
the 10 most common given names. Add a table to `DATA.md` under a new heading "Measured after normalisation".
*Done when:* every number in the table can be reproduced by a query that you also paste into the file.

### T8. More normaliser edge cases (45 min)
*File:* `backend/tests/test_normalize.py` and, only if a test fails for a good reason, `backend/src/linkage/normalize.py`.
Write 15 more test cases: names with accents, double-barrelled names, phone numbers with extensions, postal codes with spaces
or letters, dates at the edges (1901-01-01, today, tomorrow). When a test shows a real bug, tell the team before changing code.

### T9. Demo script and slides (60 min, no code)
*File:* `docs/demo_script.md`.
A 5-minute demo: (1) look up a patient with a nickname, (2) add a new record and watch it link, (3) resolve one review item,
(4) show the metrics page, (5) show the query-plan evidence. Write what to click, what to say, and the one number to quote at
each step.

### T10. Pre-submission checklist run (30 min, on the day)
Go through the brief's submission checklist line by line against the repository and tick it off in
`docs/submission_checklist.md`: repository from the starter template, README, `.env.example`, pinned dependencies, tests,
OpenAPI, `/health`, `/version`, AI_USAGE.md, DATA.md, predictions file for the sealed test set, no secrets in history.
