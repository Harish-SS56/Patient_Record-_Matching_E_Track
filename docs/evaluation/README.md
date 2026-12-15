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
| `lessons.md` | plain-language reading of the dev errors, with examples, and three changes to try next |
| `blocking_passes.md` | what each blocking pass adds and what the extra rules would cost |
| `test_score.json` | the sealed test partition scored once on the committed predictions (F1 0.9984), produced by `backend/experiments/score_predictions.py` |
| `fit_diagnostics.md`, `.json` | overfitting and underfitting checks: train against dev, learning curve, model capacity, threshold curve, and the name-frequency leak |
| `preprocessing_audit.md`, `.json` | every normalisation step run over all 200,000 raw records: what is dropped and why, idempotence, malformed rows |
| `semantic_blocking.md`, `.json` | name embeddings as an extra blocking pass: measured, not adopted |
| `rag_retrieval.md`, `.json` | lexical, embedding and hybrid documentation search on 43 questions: measured, not adopted |
| `../data-model/query_plans.md` | EXPLAIN ANALYZE before and after the indexes |

Regenerate: `python -m linkage evaluate --partition dev`, `python -m linkage experiments`, `python -m linkage explain`,
`python -m linkage robustness`, `python -m linkage assistant-eval`.

**Which report was generated when.** The dev report (`results_dev.json`, `error_analysis_dev.md`), `ablations.*` and `robustness.*` were regenerated from a fresh load of all 200,000 records on the final blocking (passes B1 to B11), with the shipped model unchanged. Not regenerated, and said so where they are used:
* `results_test.json`, `error_analysis_test.md` and the test columns below were produced before passes B10 and B11 existed (an earlier rehearsal run). They were not regenerated. The committed predictions, made with the final code, were scored once instead: see "Sealed test, final run" below.
* `llm_adjudication.*` (the language-model experiment on the 163 pairs in the dev review band) was measured on the earlier candidate set and has not been repeated, because the API credit ran out partway through (the Opus-informed row is incomplete). With B10 and B11 the band holds somewhat different pairs. The structure of the finding does not depend on it; the exact figures do.

**Is it overfitted or underfitted?** `fit_diagnostics.md` answers with the partitions the model may see (train, calib, dev; never test).
Train and dev average precision are 0.99999 and 0.99993 and pair F1 is 0.9990 against 0.9976 at the shipped threshold, so the gap is
small; the learning curve is flat from a quarter of the training pairs, so more data would not help; trees with 3 to 127 leaves score
within 0.0003 of each other on dev, so the model is not too small either; and F1 changes by less than 0.001 anywhere between
thresholds 0.4 and 0.7. **One leak is measured and left in:** the name-frequency features use counts over all records, dev and test
included. With counts from train and calib only, dev F1 is **0.9976 instead of 0.9986**, so read the sealed result against about
0.998, not 0.9986. (The earlier rehearsal test F1 of 0.9982 is consistent with that.) Fixing it needs leave-one-out counts and a
retrain. `preprocessing_audit.md` shows the normaliser's effect on every record: no duplicate keys, no malformed rows, every cleaner
idempotent, and a list of the values it drops (placeholder dates and phones, lost-digit phones and postal codes).

**Uncertainty.** Every headline number in `results_dev.json` has a 95% interval from a bootstrap that resamples households
(pairs inside a household are not independent): model + clustering F1 0.9986 [0.9979, 0.9992], E1 0.9637 [0.9592, 0.9677],
E0 0.7328 [0.7233, 0.7417]. The evaluation also writes the precision-recall curve, the calibration (reliability) curve and the
review-workload curve (how much F1 a reviewer buys per pair reviewed) that the Metrics page draws.

**Robustness in one line.** At three times the noise the model's F1 is 0.9875, the rules' 0.887 and exact match's 0.386; blocking
recall drops from 99.8% to 95.8%, which is what limits the model (`robustness.md`). Two extra blocking passes (B10, B11) lifted that
from 93.2% and the F1 from 0.984; `blocking_passes.md` has the measurements behind them.

**Baselines.** E0 exact match on given name + family name + date of birth; E1 hand-weighted similarity rules with a tuned
threshold. The model has to beat both on the same partition with the same metric.

## Results: dev and the rehearsal test partition

The test partition was scored once, after the model, thresholds and blocking were fixed (`python -m linkage evaluate --partition test --final`). Changing the model after this point would make the test numbers a tuning set, so they should be regenerated only for a model that has not been tuned against them.

**The two column groups come from different code versions.** The dev column is the current code (blocking passes B1 to B11). The test columns were produced at commit `7658acf`, before B10 and B11 were added. B10 and B11 were designed and chosen on dev and on freshly generated noisy datasets, never on test. Before B10 and B11 the dev numbers were F1 0.9982 and blocking recall 0.9939, which is what the test columns should be compared with.

### Sealed test, final run

The file `predictions/test_predictions.csv` was produced by the final code (passes B1 to B11, normaliser as committed) and, after all tuning had stopped, scored once with no database and no model, only the file and `data/truth/`:

```
python backend/experiments/score_predictions.py predictions/test_predictions.csv --partition test --final
```

| records | true entities | predicted entities | pairwise precision | pairwise recall | pairwise F1 |
|---|---|---|---|---|---|
| 40,555 | 15,382 | 15,399 | 0.9985 | 0.9982 | **0.9984** |

(`test_score.json`.) The same script reproduces the dev result from a predictions file for the dev partition (precision 0.9989, recall 0.9983, F1 0.9986), which is how it was checked. This is the second time the sealed partition was scored, after the earlier rehearsal run above (F1 0.9982); nothing was tuned between the two runs, and the result is in line with the 0.9976 to 0.998 expected from the name-count caveat in `fit_diagnostics.md`. There is no confidence interval for it; the dev intervals (`results_dev.json`) show the size of the noise to expect.

| method | dev F1 | test F1 | test precision | test recall |
|---|---|---|---|---|
| E0 exact match | 0.7328 | 0.7271 | 1.0000 | 0.5713 |
| E1 rules | 0.9637 | 0.9659 | 0.9759 | 0.9561 |
| Model, connected components | 0.9948 | 0.9955 | 0.9926 | 0.9985 |
| Model + consistent clustering (shipped) | **0.9986** | 0.9982 | 0.9990 | 0.9974 |
| blocking recall | 0.9976 | 0.9946 | | |

## Online latency

`POST /v1/match` against the full 200,000-record database, measured over real HTTP with 60 calls after a warm-up (five different
probe records: nickname, surname typo, swapped names, missing date of birth, a stranger). Laptop (Ryzen 7 6800H), PostgreSQL 17
on the same machine, Windows, one worker, a new database connection per request.

| | median | p95 | max |
|---|---|---|---|
| client-observed | 71 ms | 165 ms | 171 ms |
| server-reported `took_ms` | about 30 ms | | 39 ms |

Between 0 and 205 candidate records were scored per request. The gap between the two rows is connection set-up and HTTP overhead;
a connection pool, added since, removes most of it; the measurement was not repeated.
