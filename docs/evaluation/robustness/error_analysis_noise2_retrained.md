# Evaluation and error analysis: dev partition

Model `lgbm-cc7f87e4`; thresholds {'t_link': 0.48, 't_merge': 0.48, 't_review_low': 0.312, 't_review_high': 0.9, 'dev_f1': 0.9943064182194616}. 12,091 records, 23,705 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 0.9998 | 0.3602 | **0.5296** |
| E1 hand-weighted similarity rules | 0.9545 | 0.9212 | **0.9376** |
| Model, connected components | 0.9778 | 0.9925 | **0.9851** |
| Model + consistent clustering (shipped) | 0.9967 | 0.9919 | **0.9943** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.5296 [0.5164, 0.5472]
* E1: 0.9376 [0.9304, 0.9445]
* model, components: 0.9851 [0.9799, 0.9901]
* model + consistent clustering: 0.9943 [0.9920, 0.9959]

## What human review buys

166 candidate pairs fall inside the review band [0.312, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9967 | 0.9919 | 0.9943 |
| 10 | 0.04% | 0.9971 | 0.9919 | 0.9945 |
| 25 | 0.10% | 0.9976 | 0.9921 | 0.9948 |
| 50 | 0.21% | 0.9980 | 0.9922 | 0.9951 |
| 100 | 0.42% | 0.9989 | 0.9922 | 0.9956 |
| 166 | 0.70% | 0.9995 | 0.9922 | 0.9959 |

## Blocking

Recall of the candidate set: **0.9737** (15,493 true pairs, 23,705 candidates, reduction ratio 0.99968).

| pass | pairs | recall alone | precision alone | found only by this pass |
|---|---|---|---|---|
| B1 | 14,912 | 0.7316 | 0.7601 | 72 |
| B2 | 8,912 | 0.5742 | 0.9982 | 7 |
| B3 | 11,334 | 0.5249 | 0.7176 | 479 |
| B4 | 4,787 | 0.2434 | 0.7878 | 88 |
| B5 | 480 | 0.0089 | 0.2875 | 138 |
| B6 | 10,350 | 0.6498 | 0.9727 | 472 |
| B7 | 11,972 | 0.7385 | 0.9557 | 104 |
| B8 | 909 | 0.0548 | 0.9340 | 319 |

## What the model gets wrong

51 false-positive pairs and 125 false-negative pairs, out of 15,493 true pairs.

### False positives: who gets merged by mistake

* **twin**: 29
* **jr_sr**: 6
* **family**: 5
* **family + same name**: 4
* **jr_sr + same name**: 3
* **twin + same name**: 2
* **different household**: 2

### False negatives: why a true pair was missed

* **not proposed by blocking**: 110
* **scored below threshold**: 9
* **scored above threshold but split by clustering**: 6

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 72 | 58% | 1.32% |
| initial_given | 60 | 48% | 2.68% |
| dob_missing | 54 | 43% | 4.85% |
| family_typo | 52 | 42% | 2.15% |
| given_typo | 42 | 34% | 2.07% |
| addr_missing | 39 | 31% | 1.32% |
| member_missing | 35 | 28% | 1.43% |
| nickname | 33 | 26% | 1.36% |
| dob_year | 27 | 22% | 4.29% |
| swapped_names | 26 | 21% | 1.90% |
| old_phone | 26 | 21% | 1.88% |
| placeholder | 26 | 21% | 2.68% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| PHARM / PHARM | 36 | 8 |
| HOSP / PHARM | 13 | 20 |
| CLINIC / PHARM | 18 | 6 |
| CLINIC / CLINIC | 17 | 5 |
| CLAIMS / PHARM | 12 | 7 |
| HOSP / HOSP | 11 | 1 |
| CLINIC / HOSP | 7 | 2 |
| CLAIMS / CLINIC | 7 | 0 |
| CLAIMS / HOSP | 3 | 2 |
| CLAIMS / CLAIMS | 1 | 0 |

### Most confident false positives

* score 1.000, noise: nickname, placeholder
  * A: tim king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: tim king; M; 2616560862; 984 carmen field, west ryan
* score 1.000, noise: initial_given
  * A: t king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: tim king; 2020-12-14; M; 2616560862
* score 1.000, noise: family_typo, nickname, placeholder
  * A: tim kking; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: tim king; M; 2616560862; 984 carmen field, west ryan
* score 1.000, noise: nickname, placeholder
  * A: tim king; M; 2616560862; 984 carmen field, west ryan
  * B: tim king; 2020-12-14; M; 2616560862
* score 0.994, noise: initial_given
  * A: tim king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: t king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
* score 0.994, noise: family_typo, initial_given
  * A: t king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: tim kking; 2020-12-14; M; 2616560862; 984 carmen field, west ryan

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
* score 0.625, noise: addr_missing, given_typo, phone_missing
  * A: may dennis; 1971-07-08; F
  * B: amy dennis; 1971-07-08; F; 7809991999; 3597 wallace center, south jasmine
* score 0.565, noise: addr_typo, dob_missing, member_typo, nickname, old_address, swapped_names
  * A: alex duncan; 1993-01-06; M; 6294157010; 825 jennings parkwah, west jennifer
  * B: duncan xander; M; 6294157010; 2800 mason freeway, caitlynville
