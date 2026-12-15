# Evaluation and error analysis: dev partition

Model `lgbm-1178755e`; thresholds {'t_link': 0.56, 't_merge': 0.56, 't_review_low': 0.306, 't_review_high': 0.9, 'dev_f1': 0.9982092108848835}. 12,021 records, 26,680 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 0.9988 | 0.3582 | **0.5273** |
| E1 hand-weighted similarity rules | 0.9194 | 0.9134 | **0.9164** |
| Model, connected components | 0.9703 | 0.9947 | **0.9823** |
| Model + consistent clustering (shipped) | 0.9939 | 0.9910 | **0.9924** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.5273 [0.5134, 0.5404]
* E1: 0.9164 [0.9064, 0.9258]
* model, components: 0.9823 [0.9770, 0.9863]
* model + consistent clustering: 0.9924 [0.9895, 0.9945]

## What human review buys

350 candidate pairs fall inside the review band [0.306, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9939 | 0.9910 | 0.9924 |
| 10 | 0.04% | 0.9939 | 0.9913 | 0.9926 |
| 25 | 0.09% | 0.9944 | 0.9908 | 0.9926 |
| 50 | 0.19% | 0.9958 | 0.9910 | 0.9934 |
| 100 | 0.38% | 0.9984 | 0.9918 | 0.9951 |
| 200 | 0.75% | 0.9989 | 0.9926 | 0.9957 |
| 350 | 1.31% | 0.9989 | 0.9926 | 0.9957 |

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

96 false-positive pairs and 142 false-negative pairs, out of 15,708 true pairs.

### False positives: who gets merged by mistake

* **twin**: 64
* **different household**: 18
* **twin + same name**: 7
* **jr_sr + same name**: 3
* **different household + same name**: 2
* **jr_sr**: 2

### False negatives: why a true pair was missed

* **not proposed by blocking**: 85
* **scored below threshold**: 34
* **scored above threshold but split by clustering**: 23

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 102 | 72% | 1.73% |
| family_typo | 76 | 54% | 2.97% |
| dob_missing | 58 | 41% | 5.66% |
| initial_given | 56 | 39% | 2.42% |
| member_missing | 50 | 35% | 1.83% |
| nickname | 50 | 35% | 2.10% |
| addr_missing | 49 | 35% | 1.61% |
| dob_year | 34 | 24% | 4.43% |
| old_address | 33 | 23% | 1.25% |
| given_typo | 32 | 23% | 1.60% |
| given_phonetic | 24 | 17% | 2.62% |
| placeholder | 23 | 16% | 2.48% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| PHARM / PHARM | 44 | 6 |
| CLINIC / PHARM | 7 | 31 |
| CLINIC / HOSP | 15 | 17 |
| CLINIC / CLINIC | 19 | 4 |
| CLAIMS / CLINIC | 14 | 7 |
| CLAIMS / PHARM | 15 | 4 |
| HOSP / PHARM | 10 | 9 |
| HOSP / HOSP | 6 | 10 |
| CLAIMS / HOSP | 6 | 8 |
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
* score 0.999, noise: nickname, phone_missing, swapped_names
  * A: graham tommy; 1999-06-14; M; 638 campbell ports, port christine
  * B: tommy graham; 1999-06-14; M; 6357949195; 638 campbell ports, port christine

### Highest-scoring false negatives

* score 0.999, noise: addr_missing, dob_swap_dm, member_typo, nickname, old_phone, phone_missing
  * A: sandy B petersen; 1964-10-08; F
  * B: sandra petersen; 1964-08-10; F; 8271 ricardo camp, kevinview
* score 0.998, noise: dob_swap_dm, family_phonetic, initial_given, member_missing, old_address, phone_missing
  * A: c kala; 1970-07-11; M; 6563740696; 68 buch st, ongole
  * B: c kalah; 1970-11-07; M; 68 buch st, ongole
* score 0.998, noise: family_typo, gender_missing, given_typo, initial_given, phone_missing, swapped_names
  * A: balasubramanian iikbal; 1969-01-19; M; h no 108 54 dara cir, firozabad
  * B: i ballasubramanian; 1969-01-19; h no 108 54 dara cir, firozabad
* score 0.998, noise: family_typo, gender_missing, initial_given, phone_missing
  * A: i ballasubramanian; 1969-01-19; h no 108 54 dara cir, firozabad
  * B: ikbal balasubramanian; 1969-01-19; M; h no 108 54 dara cir, firozabad
* score 0.998, noise: addr_missing, given_typo, member_typo, old_address, phone_missing
  * A: anthony watson; 2014-03-27; M; 3535915743
  * B: atnhony watson; 2014-03-27; M
* score 0.998, noise: nickname, phone_missing
  * A: maddy williams; 1968-12-13; F; 1075 ivan overpass, north melissafort
  * B: madison williams; 1968-12-13; F; 1075 ivan overpass, north melissafort
