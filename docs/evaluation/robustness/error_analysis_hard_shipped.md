# Evaluation and error analysis: dev partition

Model `lgbm-1178755e`; thresholds {'t_link': 0.56, 't_merge': 0.56, 't_review_low': 0.306, 't_review_high': 0.9, 'dev_f1': 0.9982092108848835}. 12,021 records, 24,090 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 0.9988 | 0.3582 | **0.5273** |
| E1 hand-weighted similarity rules | 0.9215 | 0.9120 | **0.9167** |
| Model, connected components | 0.9741 | 0.9899 | **0.9819** |
| Model + consistent clustering (shipped) | 0.9938 | 0.9862 | **0.9900** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.5273 [0.5134, 0.5404]
* E1: 0.9167 [0.9075, 0.9256]
* model, components: 0.9819 [0.9769, 0.9866]
* model + consistent clustering: 0.9900 [0.9869, 0.9925]

## What human review buys

278 candidate pairs fall inside the review band [0.306, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9938 | 0.9862 | 0.9900 |
| 10 | 0.04% | 0.9942 | 0.9859 | 0.9901 |
| 25 | 0.10% | 0.9944 | 0.9860 | 0.9902 |
| 50 | 0.21% | 0.9972 | 0.9870 | 0.9921 |
| 100 | 0.41% | 0.9984 | 0.9878 | 0.9931 |
| 200 | 0.83% | 0.9988 | 0.9880 | 0.9933 |
| 278 | 1.15% | 0.9988 | 0.9880 | 0.9933 |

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

96 false-positive pairs and 217 false-negative pairs, out of 15,708 true pairs.

### False positives: who gets merged by mistake

* **twin**: 63
* **different household**: 18
* **twin + same name**: 7
* **family**: 2
* **different household + same name**: 2
* **jr_sr + same name**: 2
* **jr_sr**: 2

### False negatives: why a true pair was missed

* **not proposed by blocking**: 162
* **scored below threshold**: 33
* **scored above threshold but split by clustering**: 22

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 168 | 77% | 2.86% |
| family_typo | 114 | 53% | 4.46% |
| initial_given | 85 | 39% | 3.67% |
| dob_missing | 78 | 36% | 7.62% |
| member_missing | 68 | 31% | 2.49% |
| addr_missing | 63 | 29% | 2.08% |
| nickname | 61 | 28% | 2.57% |
| given_typo | 61 | 28% | 3.04% |
| swapped_names | 53 | 24% | 3.70% |
| dob_year | 50 | 23% | 6.52% |
| old_address | 49 | 23% | 1.85% |
| given_phonetic | 30 | 14% | 3.27% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| PHARM / PHARM | 53 | 6 |
| CLINIC / PHARM | 21 | 31 |
| CLINIC / CLINIC | 39 | 4 |
| CLINIC / HOSP | 21 | 20 |
| CLAIMS / CLINIC | 22 | 5 |
| HOSP / HOSP | 16 | 10 |
| HOSP / PHARM | 16 | 9 |
| CLAIMS / PHARM | 16 | 3 |
| CLAIMS / HOSP | 7 | 8 |
| CLAIMS / CLAIMS | 6 | 0 |

### Most confident false positives

* score 1.000, noise: addr_typo, member_missing, old_address, phone_missing
  * A: katherine C dodson; 2023-04-30; F; 9665561665; 806 tammy tunnel, lake ryan
  * B: katie dodson; 2023-04-30; F
* score 1.000, noise: old_address, phone_missing
  * A: katherine C dodson; 2023-04-30; F; 9665561665; 806 tammy tunnel, lake ryan
  * B: katie dodson; 2023-04-30; F
* score 1.000, noise: addr_typo, old_address, phone_missing
  * A: katherine C dodson; 2023-04-30; F; 9665561665; 806 tammy tunnel, lake ryan
  * B: katie dodson; 2023-04-30; F
* score 0.999, noise: member_missing, old_address, phone_missing
  * A: katherine C dodson; 2023-04-30; F; 9665561665; 806 tammy tunnel, lake ryan
  * B: katie dodson; 2023-04-30; F
* score 0.999, noise: addr_missing, given_phonetic, old_address
  * A: chandres saxena; 1986-10-22; M; 9197763463
  * B: chandran saxena; 1986-10-22; M; 9197763463
* score 0.999, noise: dob_missing, phone_missing
  * A: gary hoffman; M; 9959 chase extensions, mooreberg
  * B: gary hoffman; 1959-06-18; M; 5597704125; 9959 chase extensions, mooreberg

### Highest-scoring false negatives

* score 0.999, noise: addr_missing, dob_swap_dm, member_typo, nickname, old_phone, phone_missing
  * A: sandy B petersen; 1964-10-08; F
  * B: sandra petersen; 1964-08-10; F; 8271 ricardo camp, kevinview
* score 0.998, noise: dob_swap_dm, family_phonetic, initial_given, member_missing, old_address, phone_missing
  * A: c kala; 1970-07-11; M; 6563740696; 68 buch st, ongole
  * B: c kalah; 1970-11-07; M; 68 buch st, ongole
* score 0.998, noise: family_typo, gender_missing, initial_given, phone_missing
  * A: i ballasubramanian; 1969-01-19; h no 108 54 dara cir, firozabad
  * B: ikbal balasubramanian; 1969-01-19; M; h no 108 54 dara cir, firozabad
* score 0.998, noise: addr_missing, given_typo, member_typo, old_address, phone_missing
  * A: anthony watson; 2014-03-27; M; 3535915743
  * B: atnhony watson; 2014-03-27; M
* score 0.998, noise: nickname, phone_missing
  * A: maddy williams; 1968-12-13; F; 1075 ivan overpass, north melissafort
  * B: madison williams; 1968-12-13; F; 1075 ivan overpass, north melissafort
* score 0.998, noise: addr_missing, dob_day, given_phonetic, phone_missing
  * A: antony hill; 2012-01-10; M; 2724887835; 5942 wright port, lancemouth
  * B: anthony hill; 2012-01-11; M
