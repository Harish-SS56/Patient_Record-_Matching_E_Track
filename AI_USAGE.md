# AI usage

An AI coding agent was used throughout this project, working in the repository under the team's direction. The team chose the
track, the architecture and the evaluation protocol, and reviewed what was produced. (Team: add the name and version of the
tool you used here.)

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

## How output was checked

* Unit tests for normalisation, adapters, clustering, metrics and truth isolation; database tests for constraints, blocking
  and incremental linking; API tests for validation and the review round trip (`backend/tests`).
* The exact-match baseline (E0) reproduces the figure the data generator reports independently (F1 0.733), which validates the
  normaliser.
* Metrics are recomputed from labels by `evaluate.py`; the model never receives labels at serving time (`test_truth_isolation.py`).
