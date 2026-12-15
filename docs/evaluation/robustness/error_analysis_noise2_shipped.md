# Evaluation and error analysis: dev partition

Model `lgbm-1178755e`; thresholds {'t_link': 0.56, 't_merge': 0.56, 't_review_low': 0.306, 't_review_high': 0.9, 'dev_f1': 0.9982092108848835}. 12,091 records, 25,836 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 0.9998 | 0.3602 | **0.5296** |
| E1 hand-weighted similarity rules | 0.9546 | 0.9232 | **0.9386** |
| Model, connected components | 0.9766 | 0.9950 | **0.9857** |
| Model + consistent clustering (shipped) | 0.9985 | 0.9934 | **0.9959** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.5296 [0.5164, 0.5472]
* E1: 0.9386 [0.9316, 0.9460]
* model, components: 0.9857 [0.9805, 0.9906]
* model + consistent clustering: 0.9959 [0.9945, 0.9972]

## What human review buys

309 candidate pairs fall inside the review band [0.306, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9985 | 0.9933 | 0.9959 |
| 10 | 0.04% | 0.9985 | 0.9935 | 0.9960 |
| 25 | 0.10% | 0.9985 | 0.9936 | 0.9960 |
| 50 | 0.19% | 0.9994 | 0.9936 | 0.9965 |
| 100 | 0.39% | 0.9994 | 0.9937 | 0.9965 |
| 200 | 0.77% | 0.9996 | 0.9939 | 0.9967 |
| 309 | 1.20% | 0.9997 | 0.9941 | 0.9969 |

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

23 false-positive pairs and 103 false-negative pairs, out of 15,493 true pairs.

### False positives: who gets merged by mistake

* **twin**: 13
* **family + same name**: 4
* **twin + same name**: 2
* **different household**: 2
* **family**: 2

### False negatives: why a true pair was missed

* **not proposed by blocking**: 69
* **scored below threshold**: 22
* **scored above threshold but split by clustering**: 12

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 62 | 60% | 1.14% |
| initial_given | 48 | 47% | 2.15% |
| dob_missing | 46 | 45% | 4.13% |
| addr_missing | 45 | 44% | 1.52% |
| family_typo | 39 | 38% | 1.62% |
| given_typo | 35 | 34% | 1.72% |
| dob_year | 29 | 28% | 4.60% |
| member_missing | 28 | 27% | 1.14% |
| nickname | 24 | 23% | 0.99% |
| family_phonetic | 22 | 21% | 2.69% |
| swapped_names | 22 | 21% | 1.61% |
| old_address | 15 | 15% | 0.55% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| PHARM / PHARM | 27 | 6 |
| CLINIC / PHARM | 17 | 5 |
| HOSP / PHARM | 11 | 6 |
| CLINIC / CLINIC | 12 | 2 |
| CLAIMS / PHARM | 8 | 4 |
| CLAIMS / CLAIMS | 6 | 0 |
| CLAIMS / CLINIC | 6 | 0 |
| CLAIMS / HOSP | 6 | 0 |
| HOSP / HOSP | 6 | 0 |
| CLINIC / HOSP | 4 | 0 |

### Most confident false positives

* score 0.999, noise: nickname, placeholder
  * A: tim king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: tim king; M; 2616560862; 984 carmen field, west ryan
* score 0.998, noise: family_typo, nickname, placeholder
  * A: tim kking; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: tim king; M; 2616560862; 984 carmen field, west ryan
* score 0.998, noise: nickname, placeholder
  * A: tim king; M; 2616560862; 984 carmen field, west ryan
  * B: tim king; 2020-12-14; M; 2616560862
* score 0.998, noise: nickname
  * A: hari verma; 1998-03-03; M; 7872120850; 116 2 handa chowk, ongole
  * B: hardik verma; 1998-03-03; M; 7872120850; 116 2 handa chowk, ongole
* score 0.995, noise: initial_given, old_address, phone_missing
  * A: rebecca gardner; 2018-09-06; F; 1364 douglas alley, monicaberg
  * B: r gardner; 2018-09-06; F; 2113518222; 6430 erik pl, monicaberg
* score 0.973, noise: family_typo, gender_missing, initial_given, nickname, phone_missing
  * A: tom johsnton; 2024-01-13; M; 9339612406; 1056 hayes station, south kenneth
  * B: t johnston; 2024-01-13; 1056 hayes station, south kenneth

### Highest-scoring false negatives

* score 0.998, noise: family_phonetic, nickname, phone_missing
  * A: tony roberson; 1989-02-07; M; 7533782591; 749 michelle ave, south michelle
  * B: anthony robersen; 1989-02-07; M
* score 0.998, noise: addr_typo, dob_missing, member_missing, phone_missing
  * A: drew horton; 1966-01-23; M; 8009691543; 872 rice st, south traceyfurt
  * B: drew horton; M; 872 rice stret, south traceyfurt
* score 0.998, noise: addr_typo, dob_missing, member_missing, phone_missing
  * A: drew horton; M; 872 rice stret, south traceyfurt
  * B: drew horton; M; 8009691543; 872 rice st, south traceyfurt
* score 0.998, noise: family_phonetic, old_address, old_phone
  * A: corey A wilsen; 1974-12-16; M; 8804538435; 2511 dawn station, port kaylashire
  * B: corey wilson; 1974-12-16; M; 7325903502; 5836 karen curve, south brandon
* score 0.998, noise: addr_missing, dob_day, family_typo, given_typo, phone_missing, placeholder, swapped_names
  * A: alwar jevin; 1956-08-18; M
  * B: kevin talwar; 1956-08-19; M; 99 chaudhari cir, sasaram
* score 0.995, noise: addr_typo, family_phonetic, nickname, phone_missing
  * A: tony roberson; 1989-02-07; M; 7533782591; 749 michelle ave, south michelle
  * B: anthony robersen; 1989-02-07; M
