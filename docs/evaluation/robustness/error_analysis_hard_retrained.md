# Evaluation and error analysis: dev partition

Model `lgbm-5cbbc397`; thresholds {'t_link': 0.48, 't_merge': 0.48, 't_review_low': 0.078, 't_review_high': 0.9, 'dev_f1': 0.9907794403854129}. 12,021 records, 24,090 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 0.9988 | 0.3582 | **0.5273** |
| E1 hand-weighted similarity rules | 0.9215 | 0.9120 | **0.9167** |
| Model, connected components | 0.9755 | 0.9898 | **0.9826** |
| Model + consistent clustering (shipped) | 0.9931 | 0.9885 | **0.9908** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.5273 [0.5134, 0.5404]
* E1: 0.9167 [0.9075, 0.9256]
* model, components: 0.9826 [0.9781, 0.9874]
* model + consistent clustering: 0.9908 [0.9882, 0.9936]

## What human review buys

369 candidate pairs fall inside the review band [0.078, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9931 | 0.9885 | 0.9908 |
| 10 | 0.04% | 0.9936 | 0.9889 | 0.9912 |
| 25 | 0.10% | 0.9963 | 0.9888 | 0.9925 |
| 50 | 0.21% | 0.9970 | 0.9889 | 0.9930 |
| 100 | 0.41% | 0.9970 | 0.9892 | 0.9931 |
| 200 | 0.83% | 0.9983 | 0.9897 | 0.9940 |
| 369 | 1.53% | 0.9984 | 0.9897 | 0.9940 |

## Blocking

Recall of the candidate set: **0.9689** (15,708 true pairs, 24,090 candidates, reduction ratio 0.99967).

| pass | pairs | recall alone | precision alone | found only by this pass |
|---|---|---|---|---|
| B1 | 15,572 | 0.7216 | 0.7279 | 99 |
| B2 | 9,006 | 0.5710 | 0.9960 | 4 |
| B3 | 11,248 | 0.5141 | 0.7180 | 444 |
| B4 | 4,833 | 0.2579 | 0.8382 | 151 |
| B5 | 351 | 0.0062 | 0.2792 | 98 |
| B6 | 10,446 | 0.6452 | 0.9702 | 524 |
| B7 | 12,424 | 0.7320 | 0.9255 | 101 |
| B8 | 865 | 0.0526 | 0.9561 | 341 |

## What the model gets wrong

108 false-positive pairs and 181 false-negative pairs, out of 15,708 true pairs.

### False positives: who gets merged by mistake

* **twin**: 63
* **different household**: 18
* **jr_sr**: 8
* **jr_sr + same name**: 8
* **twin + same name**: 7
* **family**: 2
* **different household + same name**: 2

### False negatives: why a true pair was missed

* **not proposed by blocking**: 156
* **scored below threshold**: 17
* **scored above threshold but split by clustering**: 8

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 137 | 76% | 2.33% |
| family_typo | 99 | 55% | 3.87% |
| initial_given | 78 | 43% | 3.37% |
| dob_missing | 67 | 37% | 6.54% |
| given_typo | 55 | 30% | 2.74% |
| member_missing | 53 | 29% | 1.94% |
| swapped_names | 52 | 29% | 3.63% |
| dob_year | 43 | 24% | 5.61% |
| addr_missing | 42 | 23% | 1.38% |
| old_address | 41 | 23% | 1.55% |
| nickname | 38 | 21% | 1.60% |
| placeholder | 28 | 15% | 3.02% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| CLINIC / PHARM | 18 | 34 |
| PHARM / PHARM | 40 | 6 |
| CLINIC / CLINIC | 34 | 7 |
| CLINIC / HOSP | 18 | 20 |
| HOSP / PHARM | 18 | 9 |
| HOSP / HOSP | 13 | 10 |
| CLAIMS / PHARM | 13 | 9 |
| CLAIMS / CLINIC | 14 | 5 |
| CLAIMS / HOSP | 8 | 8 |
| CLAIMS / CLAIMS | 5 | 0 |

### Most confident false positives

* score 1.000, noise: member_missing, old_address, phone_missing
  * A: katherine C dodson; 2023-04-30; F; 9665561665; 806 tammy tunnel, lake ryan
  * B: katie S dodson; 2023-04-30; F; 806 tammy tunnel, lake ryan
* score 1.000, noise: member_missing, old_address, phone_missing
  * A: katherine C dodson; 2023-04-30; F; 9665561665; 806 tammy tunnel, lake ryan
  * B: katie dodson; 2023-04-30; F
* score 1.000, noise: addr_typo, member_missing, old_address, phone_missing
  * A: katherine C dodson; 2023-04-30; F; 9665561665; 806 tammy tunnel, lake ryan
  * B: katie dodson; 2023-04-30; F
* score 1.000, noise: old_address, phone_missing
  * A: katherine C dodson; 2023-04-30; F; 9665561665; 806 tammy tunnel, lake ryan
  * B: katie dodson; 2023-04-30; F
* score 1.000, noise: addr_typo, old_address, phone_missing
  * A: katherine C dodson; 2023-04-30; F; 9665561665; 806 tammy tunnel, lake ryan
  * B: katie dodson; 2023-04-30; F
* score 1.000, noise: initial_given
  * A: zaitra zacharia; 2023-12-30; F; 20 bakshi zila, purnia
  * B: z zacharia; 2023-12-30; F; 7221172708; 20 bakshi zila, purnia

### Highest-scoring false negatives

* score 0.992, noise: family_typo, gender_missing, initial_given, phone_missing
  * A: i ballasubramanian; 1969-01-19; h no 108 54 dara cir, firozabad
  * B: ikbal balasubramanian; 1969-01-19; M; h no 108 54 dara cir, firozabad
* score 0.989, noise: family_typo, gender_missing, initial_given, phone_missing, placeholder
  * A: i ballasubramanian; 1969-01-19; h no 108 54 dara cir, firozabad
  * B: i balasubramanian; M; 8263405138; h no 108 54 dara cir, firozabad
* score 0.988, noise: family_typo, nickname, old_address
  * A: betty R meter; 1976-12-30; F; 6529042089; 8497 green mills, marymouth
  * B: liz meyer; 1976-12-30; F; 6529042089; 7465 lawson plz, east rebeccamouth
* score 0.976, noise: addr_typo, dob_missing, member_missing, nickname, phone_missing
  * A: zach larson; 1966-08-29; M; 9154568069; 760 frank ln, jasonbuy
  * B: zachary larson; M
* score 0.976, noise: dob_missing, phone_missing
  * A: gary hoffman; M; 9959 chase extensions, mooreberg
  * B: gary hoffman; 1996-01-26; M; 7475384227
* score 0.869, noise: addr_typo, family_typo, gender_missing, given_typo, initial_given, phone_missing
  * A: kbal balasubramanian; 1969-01-19; M; 8263405138; h no 108 54 dara cir, firozabad
  * B: i ballasubramanian; 1969-01-19; h no 108 54 dara cir, firozabad
