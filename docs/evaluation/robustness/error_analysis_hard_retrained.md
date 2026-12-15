# Evaluation and error analysis: dev partition

Model `lgbm-8316c537`; thresholds {'t_link': 0.48, 't_merge': 0.48, 't_review_low': 0.052, 't_review_high': 0.9, 'dev_f1': 0.9935340022296545}. 12,021 records, 26,680 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 0.9988 | 0.3582 | **0.5273** |
| E1 hand-weighted similarity rules | 0.9194 | 0.9134 | **0.9164** |
| Model, connected components | 0.9712 | 0.9945 | **0.9827** |
| Model + consistent clustering (shipped) | 0.9942 | 0.9929 | **0.9935** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.5273 [0.5134, 0.5404]
* E1: 0.9164 [0.9064, 0.9258]
* model, components: 0.9827 [0.9777, 0.9873]
* model + consistent clustering: 0.9935 [0.9908, 0.9957]

## What human review buys

507 candidate pairs fall inside the review band [0.052, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9942 | 0.9929 | 0.9935 |
| 10 | 0.04% | 0.9960 | 0.9930 | 0.9945 |
| 25 | 0.09% | 0.9976 | 0.9931 | 0.9954 |
| 50 | 0.19% | 0.9980 | 0.9931 | 0.9956 |
| 100 | 0.38% | 0.9988 | 0.9939 | 0.9963 |
| 200 | 0.75% | 0.9992 | 0.9941 | 0.9967 |
| 400 | 1.50% | 0.9994 | 0.9944 | 0.9969 |
| 507 | 1.90% | 0.9995 | 0.9949 | 0.9972 |

## Blocking

Recall of the candidate set: **0.9857** (15,708 true pairs, 26,680 candidates, reduction ratio 0.99963).

| pass | pairs | recall alone | precision alone | found only by this pass |
|---|---|---|---|---|
| B1 | 15,572 | 0.7216 | 0.7279 | 48 |
| B2 | 9,017 | 0.5717 | 0.9960 | 4 |
| B3 | 11,248 | 0.5141 | 0.7180 | 142 |
| B4 | 4,833 | 0.2579 | 0.8382 | 38 |
| B5 | 174 | 0.0014 | 0.1264 | 22 |
| B6 | 10,461 | 0.6462 | 0.9703 | 236 |
| B7 | 12,424 | 0.7320 | 0.9255 | 48 |
| B8 | 864 | 0.0526 | 0.9560 | 44 |
| B9 | 0 | 0.0000 | 0.0000 | 0 |
| B10 | 12,838 | 0.7777 | 0.9516 | 83 |
| B11 | 13,133 | 0.6280 | 0.7511 | 155 |

## What the model gets wrong

91 false-positive pairs and 112 false-negative pairs, out of 15,708 true pairs.

### False positives: who gets merged by mistake

* **twin**: 64
* **different household**: 18
* **twin + same name**: 7
* **different household + same name**: 2

### False negatives: why a true pair was missed

* **not proposed by blocking**: 80
* **scored below threshold**: 21
* **scored above threshold but split by clustering**: 11

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 79 | 71% | 1.34% |
| family_typo | 60 | 54% | 2.35% |
| dob_missing | 51 | 46% | 4.98% |
| initial_given | 50 | 45% | 2.16% |
| member_missing | 36 | 32% | 1.32% |
| addr_missing | 31 | 28% | 1.02% |
| nickname | 30 | 27% | 1.26% |
| dob_year | 29 | 26% | 3.78% |
| old_address | 29 | 26% | 1.10% |
| given_typo | 28 | 25% | 1.40% |
| placeholder | 21 | 19% | 2.27% |
| addr_typo | 21 | 19% | 1.07% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| CLINIC / PHARM | 6 | 31 |
| PHARM / PHARM | 30 | 2 |
| CLINIC / HOSP | 13 | 17 |
| HOSP / PHARM | 14 | 9 |
| CLINIC / CLINIC | 13 | 4 |
| CLAIMS / HOSP | 8 | 8 |
| CLAIMS / PHARM | 11 | 4 |
| CLAIMS / CLINIC | 8 | 6 |
| HOSP / HOSP | 3 | 10 |
| CLAIMS / CLAIMS | 6 | 0 |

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
  * B: katie S dodson; 2023-04-30; F; 806 tammy tunnel, lake ryan
* score 1.000, noise: old_address, phone_missing
  * A: katherine C dodson; 2023-04-30; F; 9665561665; 806 tammy tunnel, lake ryan
  * B: katie dodson; 2023-04-30; F
* score 1.000, noise: addr_typo, old_address, phone_missing
  * A: katherine C dodson; 2023-04-30; F; 9665561665; 806 tammy tunnel, lake ryan
  * B: katie dodson; 2023-04-30; F

### Highest-scoring false negatives

* score 0.994, noise: family_typo, gender_missing, given_typo, initial_given, phone_missing, swapped_names
  * A: balasubramanian iikbal; 1969-01-19; M; h no 108 54 dara cir, firozabad
  * B: i ballasubramanian; 1969-01-19; h no 108 54 dara cir, firozabad
* score 0.994, noise: family_typo, gender_missing, initial_given, phone_missing
  * A: i ballasubramanian; 1969-01-19; h no 108 54 dara cir, firozabad
  * B: ikbal balasubramanian; 1969-01-19; M; h no 108 54 dara cir, firozabad
* score 0.988, noise: family_typo, gender_missing, initial_given, phone_missing, placeholder
  * A: i ballasubramanian; 1969-01-19; h no 108 54 dara cir, firozabad
  * B: i balasubramanian; M; 8263405138; h no 108 54 dara cir, firozabad
* score 0.988, noise: addr_missing, given_typo, member_typo, old_address, phone_missing
  * A: anthony watson; 2014-03-27; M; 3535915743
  * B: atnhony watson; 2014-03-27; M
* score 0.978, noise: family_typo, nickname, old_address
  * A: betty R meter; 1976-12-30; F; 6529042089; 8497 green mills, marymouth
  * B: liz meyer; 1976-12-30; F; 6529042089; 7465 lawson plz, east rebeccamouth
* score 0.974, noise: addr_typo, dob_missing, member_missing, nickname, phone_missing
  * A: zach larson; 1966-08-29; M; 9154568069; 760 frank ln, jasonbuy
  * B: zachary larson; M
