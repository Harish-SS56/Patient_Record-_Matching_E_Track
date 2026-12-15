# Evaluation

**Metric.** Pairwise precision, recall and F1 over record pairs: a predicted pair is a true positive when both records are
in the same predicted entity and the same true entity (`backend/src/linkage/evaluate.py`).

**Splits.** Entity-disjoint: no person appears in two partitions. `train` and `calib` come from the bulk data (80/20 by hash
of household), `dev` and `test` from `data/truth/split.csv`. Training fits on `train`, early stopping and calibration use
`calib`, thresholds are chosen on `dev`. `test` is scored once, at the end, with `--final`.

| File | Content |
|---|---|
| `results_dev.json`, `error_analysis_dev.md` | headline numbers, blocking recall, error taxonomy, worst mistakes |
| `ablations.md`, `ablations.json` | model comparison, feature-group ablations, calibration, blocking, clustering |
| `robustness.md`, `robustness.json`, `robustness/` | the same methods on data generated with 1.5x, 2x and 3x the noise and with more look-alikes; shipped model against a model retrained on that data |
| `late_batch_dev.json` | the prepared fifth source (TELEHEALTH) linked one record at a time, compared with a full re-cluster on the dev partition |
| `llm_adjudication.md`, `llm_adjudication.json` | does a language-model second opinion help on the pairs the model is unsure about? (dev partition, against ground truth) |
| `../data-model/query_plans.md` | EXPLAIN ANALYZE before and after the indexes |

Regenerate: `python -m linkage evaluate --partition dev`, `python -m linkage experiments`, `python -m linkage explain`,
`python -m linkage robustness`, `python -m linkage assistant-eval`.

**Which report was generated when.** `results_dev.json` and `error_analysis_dev.md` were regenerated on the final code (after the extra name variants and the fifth-source blocking pass were merged; the model, thresholds and every headline number are the same to four decimals). `ablations.*`, `robustness.*` and `llm_adjudication.*` were generated just before that merge; rerunning them would change candidate-pair counts by a handful and nothing at the precision quoted in the text.

**Uncertainty.** Every headline number in `results_dev.json` has a 95% interval from a bootstrap that resamples households
(pairs inside a household are not independent): model + clustering F1 0.9982 [0.9975, 0.9989], E1 0.9637 [0.9592, 0.9677],
E0 0.7328 [0.7233, 0.7417]. The evaluation also writes the precision-recall curve, the calibration (reliability) curve and the
review-workload curve (how much F1 a reviewer buys per pair reviewed) that the Metrics page draws.

**Robustness in one line.** At three times the noise the model's F1 is 0.984, the rules' 0.886 and exact match's 0.386; blocking
recall drops from 99.4% to 93.2%, which is what limits the model (`robustness.md`).

**Baselines.** E0 exact match on given name + family name + date of birth; E1 hand-weighted similarity rules with a tuned
threshold. The model has to beat both on the same partition with the same metric.

## Results: dev and the rehearsal test partition

The test partition was scored once, after the model, thresholds and blocking were fixed (`python -m linkage evaluate --partition test --final`). Changing the model after this point would make the test numbers a tuning set, so they should be regenerated only for a model that has not been tuned against them.

| method | dev F1 | test F1 | test precision | test recall |
|---|---|---|---|---|
| E0 exact match | 0.7328 | 0.7271 | 1.0000 | 0.5713 |
| E1 rules | 0.9637 | 0.9659 | 0.9759 | 0.9561 |
| Model, connected components | 0.9955 | 0.9955 | 0.9926 | 0.9985 |
| Model + consistent clustering (shipped) | 0.9982 | 0.9982 | 0.9990 | 0.9974 |
| blocking recall | 0.9939 | 0.9946 | | |

## Online latency

`POST /v1/match` against the full 200,000-record database, measured over real HTTP with 60 calls after a warm-up (five different
probe records: nickname, surname typo, swapped names, missing date of birth, a stranger). Laptop (Ryzen 7 6800H), PostgreSQL 17
on the same machine, Windows, one worker, a new database connection per request.

| | median | p95 | max |
|---|---|---|---|
| client-observed | 71 ms | 165 ms | 171 ms |
| server-reported `took_ms` | about 30 ms | | 39 ms |

Between 0 and 205 candidate records were scored per request. The gap between the two rows is connection set-up and HTTP overhead;
a connection pool would remove most of it and has not been added.
