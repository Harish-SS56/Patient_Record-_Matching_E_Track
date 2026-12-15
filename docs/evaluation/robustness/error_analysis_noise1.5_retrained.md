# Evaluation and error analysis: dev partition

Model `lgbm-3f37895b`; thresholds {'t_link': 0.5, 't_merge': 0.5, 't_review_low': 0.174, 't_review_high': 0.9, 'dev_f1': 0.9965553100220979}. 11,982 records, 24,513 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 1.0000 | 0.4417 | **0.6127** |
| E1 hand-weighted similarity rules | 0.9661 | 0.9503 | **0.9582** |
| Model, connected components | 0.9871 | 0.9959 | **0.9915** |
| Model + consistent clustering (shipped) | 0.9988 | 0.9943 | **0.9966** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.6127 [0.5995, 0.6265]
* E1: 0.9582 [0.9527, 0.9636]
* model, components: 0.9915 [0.9873, 0.9948]
* model + consistent clustering: 0.9966 [0.9952, 0.9978]

## What human review buys

234 candidate pairs fall inside the review band [0.174, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9988 | 0.9943 | 0.9966 |
| 10 | 0.04% | 0.9992 | 0.9943 | 0.9968 |
| 25 | 0.10% | 0.9992 | 0.9949 | 0.9971 |
| 50 | 0.20% | 0.9992 | 0.9953 | 0.9972 |
| 100 | 0.41% | 0.9995 | 0.9954 | 0.9974 |
| 200 | 0.82% | 0.9997 | 0.9954 | 0.9975 |
| 234 | 0.95% | 0.9997 | 0.9954 | 0.9975 |

## Blocking

Recall of the candidate set: **0.9865** (15,421 true pairs, 24,513 candidates, reduction ratio 0.99966).

| pass | pairs | recall alone | precision alone | found only by this pass |
|---|---|---|---|---|
| B1 | 15,837 | 0.7868 | 0.7661 | 40 |
| B2 | 10,136 | 0.6567 | 0.9991 | 3 |
| B3 | 13,608 | 0.6197 | 0.7023 | 397 |
| B4 | 5,171 | 0.2742 | 0.8176 | 60 |
| B5 | 308 | 0.0042 | 0.2110 | 65 |
| B6 | 11,169 | 0.7087 | 0.9785 | 298 |
| B7 | 12,861 | 0.7988 | 0.9579 | 65 |
| B8 | 737 | 0.0473 | 0.9891 | 207 |

## What the model gets wrong

18 false-positive pairs and 88 false-negative pairs, out of 15,421 true pairs.

### False positives: who gets merged by mistake

* **twin**: 14
* **jr_sr + same name**: 4

### False negatives: why a true pair was missed

* **not proposed by blocking**: 62
* **scored above threshold but split by clustering**: 14
* **scored below threshold**: 12

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 52 | 59% | 1.21% |
| initial_given | 32 | 36% | 1.79% |
| nickname | 27 | 31% | 1.28% |
| old_address | 25 | 28% | 0.83% |
| member_missing | 22 | 25% | 1.05% |
| given_typo | 22 | 25% | 1.35% |
| family_typo | 22 | 25% | 1.10% |
| placeholder | 21 | 24% | 3.63% |
| swapped_names | 21 | 24% | 1.91% |
| dob_missing | 18 | 20% | 2.42% |
| phone_typo | 15 | 17% | 1.71% |
| addr_missing | 14 | 16% | 0.61% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| PHARM / PHARM | 26 | 4 |
| HOSP / PHARM | 13 | 3 |
| CLINIC / CLINIC | 11 | 2 |
| HOSP / HOSP | 11 | 2 |
| CLINIC / PHARM | 9 | 1 |
| CLINIC / HOSP | 4 | 4 |
| CLAIMS / CLAIMS | 5 | 0 |
| CLAIMS / PHARM | 4 | 1 |
| CLAIMS / CLINIC | 3 | 0 |
| CLAIMS / HOSP | 2 | 1 |

### Most confident false positives

* score 1.000, noise: member_missing, old_address, placeholder, swapped_names
  * A: agarwal harini; 2010-08-30; F; 9099804582
  * B: agarwal harita; 2010-08-30; F; 9099804582; h no 134 50 chand ganj, aligarh
* score 0.992, noise: dob_day, initial_given, swapped_names
  * A: r herrera; 1968-04-15; M; 6737528542; 710 john heights, east chrisfort
  * B: herrera randy; 1968-04-16; M; 6737528542; 710 john heights, east chrisfort
* score 0.991, noise: addr_missing, initial_given, member_missing, phone_missing
  * A: erica white; 2025-06-22; F; 503 victoria summit, new sheryl
  * B: e white; 2025-06-22; F
* score 0.991, noise: addr_missing, initial_given, member_missing, phone_missing
  * A: erica white; 2025-06-22; F; 503 victoria summit, new sheryl
  * B: e white; 2025-06-22; F
* score 0.991, noise: addr_missing, initial_given, member_missing, phone_missing
  * A: erica white; 2025-06-22; F; 503 victoria summit, new sheryl
  * B: e white; 2025-06-22; F
* score 0.972, noise: addr_missing, dob_day, initial_given, member_missing
  * A: r herrera; 1968-04-15; M; 6737528542; 710 john heights, east chrisfort
  * B: randy herrera; 1968-04-16; M; 6737528542

### Highest-scoring false negatives

* score 0.998, noise: given_typo, phone_missing, phone_typo
  * A: pam K wagner; 1946-10-17; F; 2662953732; 401 castillo villages, south samuel
  * B: pma K wagner; 1946-10-17; F; 401 castillo villages, south samuel
* score 0.991, noise: addr_missing, nickname
  * A: sarah mitchell; 1971-06-27; F; 4075170077; 9663 anthony parks, williamsland
  * B: sally mitchell; 1971-06-27; F; 4075170077
* score 0.991, noise: addr_missing, initial_given, member_missing, phone_missing
  * A: eileen white; 2025-06-22; F; 4195906475; 503 victoria summit, new sheryl
  * B: e white; 2025-06-22; F
* score 0.991, noise: addr_missing, given_typo, initial_given, member_missing, phone_missing
  * A: e white; 2025-06-22; F
  * B: eleen white; 2025-06-22; F; 4195906475; 503 victoria summit, new sheryl
* score 0.991, noise: addr_missing, initial_given, member_missing, phone_missing, phone_typo
  * A: e white; 2025-06-22; F
  * B: eileen white; 2025-06-22; F; 503 victoria summit, new sheryl
* score 0.991, noise: dob_day, initial_given, old_address, placeholder
  * A: a jones; 1939-12-13; F; 3271 shannon spur, schroederton
  * B: andrea jones; 1939-12-14; F; 143 amber streets, michaelport
