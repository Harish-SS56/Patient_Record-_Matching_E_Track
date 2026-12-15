# Evaluation and error analysis: dev partition

Model `lgbm-6266502d`; thresholds {'t_link': 0.46, 't_merge': 0.46, 't_review_low': 0.096, 't_review_high': 0.9, 'dev_f1': 0.9880325203252033}. 12,129 records, 24,299 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 0.9992 | 0.2388 | **0.3855** |
| E1 hand-weighted similarity rules | 0.9430 | 0.8380 | **0.8874** |
| Model, connected components | 0.9675 | 0.9852 | **0.9763** |
| Model + consistent clustering (shipped) | 0.9926 | 0.9836 | **0.9880** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.3855 [0.3713, 0.3999]
* E1: 0.8874 [0.8777, 0.8965]
* model, components: 0.9763 [0.9698, 0.9815]
* model + consistent clustering: 0.9880 [0.9851, 0.9907]

## What human review buys

474 candidate pairs fall inside the review band [0.096, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9926 | 0.9836 | 0.9880 |
| 10 | 0.04% | 0.9926 | 0.9838 | 0.9881 |
| 25 | 0.10% | 0.9936 | 0.9843 | 0.9889 |
| 50 | 0.21% | 0.9952 | 0.9843 | 0.9898 |
| 100 | 0.41% | 0.9965 | 0.9843 | 0.9903 |
| 200 | 0.82% | 0.9982 | 0.9847 | 0.9914 |
| 400 | 1.65% | 0.9992 | 0.9854 | 0.9923 |
| 474 | 1.95% | 0.9992 | 0.9856 | 0.9923 |

## Blocking

Recall of the candidate set: **0.9577** (15,445 true pairs, 24,299 candidates, reduction ratio 0.99967).

| pass | pairs | recall alone | precision alone | found only by this pass |
|---|---|---|---|---|
| B1 | 13,202 | 0.6254 | 0.7316 | 124 |
| B2 | 7,115 | 0.4592 | 0.9968 | 3 |
| B3 | 8,635 | 0.3857 | 0.6899 | 267 |
| B4 | 3,918 | 0.2010 | 0.7925 | 60 |
| B5 | 360 | 0.0054 | 0.2333 | 84 |
| B6 | 8,570 | 0.5367 | 0.9672 | 356 |
| B7 | 10,552 | 0.6460 | 0.9456 | 126 |
| B8 | 936 | 0.0592 | 0.9765 | 87 |
| B9 | 0 | 0.0000 | 0.0000 | 0 |
| B10 | 10,997 | 0.6905 | 0.9698 | 163 |
| B11 | 10,477 | 0.5310 | 0.7829 | 332 |

## What the model gets wrong

114 false-positive pairs and 254 false-negative pairs, out of 15,445 true pairs.

### False positives: who gets merged by mistake

* **twin**: 90
* **family**: 15
* **different household**: 5
* **twin + same name**: 3
* **jr_sr**: 1

### False negatives: why a true pair was missed

* **not proposed by blocking**: 222
* **scored below threshold**: 21
* **scored above threshold but split by clustering**: 11

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 217 | 85% | 2.81% |
| initial_given | 158 | 62% | 4.96% |
| addr_missing | 147 | 58% | 3.45% |
| family_typo | 141 | 56% | 3.75% |
| member_missing | 111 | 44% | 2.92% |
| dob_missing | 110 | 43% | 6.85% |
| old_address | 83 | 33% | 2.70% |
| placeholder | 71 | 28% | 5.34% |
| dob_year | 66 | 26% | 7.18% |
| addr_typo | 59 | 23% | 2.19% |
| family_phonetic | 53 | 21% | 4.32% |
| nickname | 45 | 18% | 1.62% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| PHARM / PHARM | 53 | 6 |
| CLINIC / PHARM | 32 | 23 |
| HOSP / PHARM | 24 | 27 |
| CLAIMS / PHARM | 20 | 26 |
| CLINIC / CLINIC | 41 | 2 |
| CLINIC / HOSP | 23 | 9 |
| HOSP / HOSP | 16 | 13 |
| CLAIMS / CLINIC | 16 | 2 |
| CLAIMS / HOSP | 15 | 3 |
| CLAIMS / CLAIMS | 14 | 3 |

### Most confident false positives

* score 0.996, noise: family_phonetic, initial_given, member_missing, old_phone, phone_missing
  * A: aadhya randhawah; 1966-02-06; F; 19 dube zila, jaipur
  * B: a randhawa; 1966-02-06; F; 6667856185; 19 dube zila, jaipur
* score 0.996, noise: addr_typo, initial_given, phone_missing
  * A: jeremy bond; 2026-08-27; M; 3327732487
  * B: j bond; 2026-08-27; M
* score 0.995, noise: family_phonetic, initial_given, member_missing, old_phone, phone_missing
  * A: aadhya randhawah; 1966-02-06; F; 19 dube zila, jaipur
  * B: a randhawa; 1966-02-06; F; 6667856185; 19 dube zila, jaipur
* score 0.995, noise: given_phonetic, initial_given, phone_missing
  * A: jeremie bond; 2026-08-27; M; 3327732487; 1116 joseph stream, east crystal
  * B: j bond; 2026-08-27; M
* score 0.995, noise: family_typo, initial_given, phone_missing
  * A: jeremy bonx; 2026-08-27; M; 3327732487; 1116 joseph stream, east crystal
  * B: j bond; 2026-08-27; M
* score 0.995, noise: addr_missing, initial_given
  * A: c hartman; 2024-12-06; M; 8228098397
  * B: charles hartman; 2024-12-06; M; 8228098397

### Highest-scoring false negatives

* score 0.996, noise: initial_given, phone_missing, swapped_names
  * A: bond jack; 2026-08-27; M; 7358408877; 1116 joseph stream, east crystal
  * B: j bond; 2026-08-27; M
* score 0.995, noise: addr_missing, initial_given, phone_missing
  * A: jack bond; 2026-08-27; M; 7358408877
  * B: j bond; 2026-08-27; M
* score 0.995, noise: initial_given, phone_missing
  * A: jack bond; 2026-08-27; M; 7358408877
  * B: j bond; 2026-08-27; M
* score 0.994, noise: initial_given, phone_missing
  * A: jack bond; 2026-08-27; M; 7358408877; 1116 joseph stream, east crystal
  * B: j bond; 2026-08-27; M
* score 0.992, noise: family_typo, maiden_name, old_address
  * A: sandy hapmton; 1983-02-10; F; 3983980214; 2966 diaz lodge, port susanton
  * B: sandy bishop; 1983-02-10; F; 3983980214; 9052 haley summit, port kennethbury
* score 0.986, noise: dob_missing, initial_given
  * A: l carter; 1967-10-23; F; 2757485360; 1483 rasmussen route, lake linda
  * B: lori carter; F; 2757485360; 1483 rasmussen route, lake linda
