# Evaluation and error analysis: dev partition

Model `lgbm-c1e2cafe`; thresholds {'t_link': 0.52, 't_merge': 0.52, 't_review_low': 0.156, 't_review_high': 0.9, 'dev_f1': 0.996637568703524}. 12,091 records, 25,836 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 0.9998 | 0.3602 | **0.5296** |
| E1 hand-weighted similarity rules | 0.9546 | 0.9232 | **0.9386** |
| Model, connected components | 0.9751 | 0.9957 | **0.9853** |
| Model + consistent clustering (shipped) | 0.9984 | 0.9948 | **0.9966** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.5296 [0.5164, 0.5472]
* E1: 0.9386 [0.9316, 0.9460]
* model, components: 0.9853 [0.9799, 0.9904]
* model + consistent clustering: 0.9966 [0.9952, 0.9978]

## What human review buys

200 candidate pairs fall inside the review band [0.156, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9984 | 0.9948 | 0.9966 |
| 10 | 0.04% | 0.9984 | 0.9948 | 0.9966 |
| 25 | 0.10% | 0.9984 | 0.9950 | 0.9967 |
| 50 | 0.19% | 0.9991 | 0.9950 | 0.9970 |
| 100 | 0.39% | 0.9991 | 0.9952 | 0.9971 |
| 200 | 0.77% | 0.9994 | 0.9952 | 0.9973 |

## Blocking

Recall of the candidate set: **0.9860** (15,493 true pairs, 25,836 candidates, reduction ratio 0.99965).

| pass | pairs | recall alone | precision alone | found only by this pass |
|---|---|---|---|---|
| B1 | 14,912 | 0.7316 | 0.7601 | 43 |
| B2 | 8,927 | 0.5752 | 0.9982 | 7 |
| B3 | 11,334 | 0.5249 | 0.7176 | 170 |
| B4 | 4,787 | 0.2434 | 0.7878 | 28 |
| B5 | 279 | 0.0026 | 0.1470 | 41 |
| B6 | 10,376 | 0.6512 | 0.9723 | 208 |
| B7 | 11,972 | 0.7385 | 0.9557 | 35 |
| B8 | 907 | 0.0547 | 0.9338 | 34 |
| B9 | 0 | 0.0000 | 0.0000 | 0 |
| B10 | 12,370 | 0.7846 | 0.9827 | 51 |
| B11 | 12,283 | 0.6233 | 0.7862 | 179 |

## What the model gets wrong

24 false-positive pairs and 80 false-negative pairs, out of 15,493 true pairs.

### False positives: who gets merged by mistake

* **twin**: 21
* **family**: 3

### False negatives: why a true pair was missed

* **not proposed by blocking**: 66
* **scored above threshold but split by clustering**: 8
* **scored below threshold**: 6

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| initial_given | 46 | 57% | 2.06% |
| phone_missing | 43 | 54% | 0.79% |
| family_typo | 35 | 44% | 1.45% |
| dob_missing | 33 | 41% | 2.96% |
| addr_missing | 33 | 41% | 1.12% |
| dob_year | 28 | 35% | 4.44% |
| given_typo | 28 | 35% | 1.38% |
| member_missing | 22 | 28% | 0.90% |
| swapped_names | 17 | 21% | 1.25% |
| family_phonetic | 15 | 19% | 1.83% |
| nickname | 15 | 19% | 0.62% |
| old_address | 14 | 18% | 0.51% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| PHARM / PHARM | 22 | 6 |
| CLINIC / PHARM | 14 | 4 |
| HOSP / PHARM | 9 | 4 |
| CLINIC / CLINIC | 5 | 5 |
| HOSP / HOSP | 9 | 1 |
| CLAIMS / HOSP | 5 | 2 |
| CLAIMS / PHARM | 6 | 0 |
| CLINIC / HOSP | 4 | 2 |
| CLAIMS / CLINIC | 5 | 0 |
| CLAIMS / CLAIMS | 1 | 0 |

### Most confident false positives

* score 1.000, noise: initial_given
  * A: t king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: tim king; 2020-12-14; M; 2616560862
* score 0.995, noise: initial_given
  * A: tim king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: t king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
* score 0.995, noise: family_typo, initial_given
  * A: t king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: tim kking; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
* score 0.993, noise: nickname
  * A: hari verma; 1998-03-03; M; 7872120850; 116 2 handa chowk, ongole
  * B: hardik verma; 1998-03-03; M; 7872120850; 116 2 handa chowk, ongole
* score 0.993, noise: initial_given, old_address, phone_missing
  * A: rebecca gardner; 2018-09-06; F; 1364 douglas alley, monicaberg
  * B: r gardner; 2018-09-06; F; 2113518222; 6430 erik pl, monicaberg
* score 0.993, noise: gender_missing, initial_given, phone_missing
  * A: thomas johnston; 2024-01-13; M; 9339612406; 1056 hayes station, south kenneth
  * B: t johnston; 2024-01-13; 1056 hayes station, south kenneth

### Highest-scoring false negatives

* score 1.000, noise: initial_given
  * A: tyler king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: t king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
* score 1.000, noise: initial_given
  * A: tyler king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: t king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
* score 1.000, noise: initial_given, swapped_names
  * A: king tyler; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: t king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
* score 1.000, noise: initial_given
  * A: tyler king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: t king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
* score 0.975, noise: addr_missing, dob_missing, phone_missing
  * A: vansha keer; 2004-10-03; F; 7139405511; 53 18 handa marg, allahabad
  * B: vansha keer; F
* score 0.924, noise: dob_year, family_typo, initial_given, member_missing, old_address, placeholder
  * A: gina jones; 1952-01-26; F; 9685455740; 5460 jorge locks, rachaelmouth
  * B: g ojnes; F; 9685455740; 5460 jorge locks, rachaelmouth
