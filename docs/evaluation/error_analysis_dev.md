# Evaluation and error analysis: dev partition

Model `lgbm-1178755e`; thresholds {'t_link': 0.56, 't_merge': 0.56, 't_review_low': 0.306, 't_review_high': 0.9, 'dev_f1': 0.9982092108848835}. 20,220 records, 51,349 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 0.9999 | 0.5783 | **0.7328** |
| E1 hand-weighted similarity rules | 0.9749 | 0.9528 | **0.9637** |
| Model, connected components | 0.9909 | 0.9988 | **0.9948** |
| Model + consistent clustering (shipped) | 0.9989 | 0.9983 | **0.9986** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.7328 [0.7233, 0.7417]
* E1: 0.9637 [0.9592, 0.9677]
* model, components: 0.9948 [0.9927, 0.9969]
* model + consistent clustering: 0.9986 [0.9979, 0.9992]

## What human review buys

213 candidate pairs fall inside the review band [0.306, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9989 | 0.9983 | 0.9986 |
| 10 | 0.02% | 0.9991 | 0.9983 | 0.9987 |
| 25 | 0.05% | 0.9991 | 0.9983 | 0.9987 |
| 50 | 0.10% | 0.9991 | 0.9986 | 0.9989 |
| 100 | 0.19% | 0.9994 | 0.9988 | 0.9991 |
| 200 | 0.39% | 0.9998 | 0.9990 | 0.9994 |
| 213 | 0.41% | 0.9998 | 0.9990 | 0.9994 |

## Blocking

Recall of the candidate set: **0.9976** (25,707 true pairs, 51,349 candidates, reduction ratio 0.99975).

| pass | pairs | recall alone | precision alone | found only by this pass |
|---|---|---|---|---|
| B1 | 32,966 | 0.8510 | 0.6636 | 21 |
| B2 | 19,474 | 0.7536 | 0.9948 | 1 |
| B3 | 25,433 | 0.7101 | 0.7178 | 97 |
| B4 | 11,119 | 0.3070 | 0.7099 | 11 |
| B5 | 166 | 0.0005 | 0.0783 | 13 |
| B6 | 21,017 | 0.7967 | 0.9745 | 135 |
| B7 | 23,845 | 0.8614 | 0.9287 | 29 |
| B8 | 849 | 0.0317 | 0.9611 | 5 |
| B9 | 0 | 0.0000 | 0.0000 | 0 |
| B10 | 23,631 | 0.8908 | 0.9691 | 23 |
| B11 | 21,635 | 0.6771 | 0.8046 | 76 |

## What the model gets wrong

28 false-positive pairs and 43 false-negative pairs, out of 25,707 true pairs.

### False positives: who gets merged by mistake

* **twin**: 22
* **jr_sr + same name**: 6

### False negatives: why a true pair was missed

* **scored below threshold**: 21
* **not proposed by blocking**: 17
* **scored above threshold but split by clustering**: 5

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 16 | 37% | 0.32% |
| addr_missing | 16 | 37% | 0.64% |
| family_typo | 15 | 35% | 0.69% |
| initial_given | 15 | 35% | 0.74% |
| dob_missing | 15 | 35% | 1.74% |
| swapped_names | 11 | 26% | 0.93% |
| addr_typo | 11 | 26% | 0.57% |
| old_phone | 10 | 23% | 0.48% |
| old_address | 10 | 23% | 0.21% |
| given_typo | 9 | 21% | 0.47% |
| nickname | 8 | 19% | 0.34% |
| dob_year | 8 | 19% | 1.38% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| HOSP / PHARM | 9 | 8 |
| CLINIC / PHARM | 8 | 4 |
| HOSP / HOSP | 0 | 9 |
| PHARM / PHARM | 8 | 1 |
| CLINIC / HOSP | 7 | 1 |
| CLINIC / CLINIC | 4 | 2 |
| CLAIMS / HOSP | 3 | 0 |
| CLAIMS / PHARM | 2 | 1 |
| CLAIMS / CLAIMS | 0 | 2 |
| CLAIMS / CLINIC | 2 | 0 |

### Most confident false positives

* score 0.999, noise: addr_typo, given_phonetic, member_typo
  * A: ridhi bhat; 2025-08-19; F; 9831271684; flat 177c srivastava marg, thrissur
  * B: radhah bhat; 2025-08-19; F; 9831271684; fllat 177c srivastava marg, thrissur
* score 0.999, noise: phone_missing, swapped_names
  * A: ridhi bhat; 2025-08-19; F; 9831271684; flat 177c srivastava marg, thrissur
  * B: bhat radha; 2025-08-19; F
* score 0.998, noise: family_typo, member_missing
  * A: stacie dawson; 2022-05-12; F; 2403768673; 2530 thomas crossing, mcculloughberg
  * B: stacey daswon; 2022-05-12; F; 9402221769; 2530 thomas crossing, mcculloughberg
* score 0.995, noise: gender_missing, old_address, phone_typo
  * A: mike K walker; 1981-01-28; 3024 haley meadow, north adam
  * B: michael walker; 1981-01-28; M; 5749202715; 8722 flores common, fowlerhaven
* score 0.995, noise: old_address
  * A: mike walker; 1981-01-28; M; 9377389966; 8722 flores common, fowlerhaven
  * B: michael walker; 1981-01-28; M; 5749202715; 8722 flores common, fowlerhaven
* score 0.985, noise: dob_swap_dm, member_missing
  * A: stacey dawson; 2022-12-05; F; 9402221769; 2530 thomas crossing, mcculloughberg
  * B: stacie dawson; 2022-05-12; F; 2403768673; 2530 thomas crossing, mcculloughberg

### Highest-scoring false negatives

* score 0.941, noise: family_typo, initial_given, nickname, old_phone, phone_missing, placeholder
  * A: c sexton; 1988-07-17; M; 3894657695; 784 michele meadow, amyview
  * B: chris sxeton; 1988-07-17; M; 784 michele meadow, amyview
* score 0.890, noise: addr_missing, family_typo, phone_missing, placeholder
  * A: amanda E hernandze; 2023-05-27; F; 6184691648; 3160 nancy parkways, nicoleville
  * B: amanda hernandez; F
* score 0.890, noise: dob_missing, phone_missing, swapped_names
  * A: chandran roy; 1969-09-17; M; 9560138611; h no 160 2 dixit marg, gaya
  * B: roy chandran; M
* score 0.615, noise: addr_missing, dob_swap_dm, initial_given, member_missing, old_phone
  * A: a dugar; 2010-06-08; M; 6371909084
  * B: anay dugar; 2010-06-08; M; 6994058646
* score 0.610, noise: initial_given, old_phone, short_form
  * A: c sexton; 1988-07-17; M; 3894657695; 784 michele meadow, amyview
  * B: chris sexton; 1988-07-17; M; 6878407381
* score 0.488, noise: addr_missing, dob_swap_dm, initial_given, member_missing, old_phone
  * A: anay dugar; 2010-08-06; M; 6994058646; h no 200 77 bhasin zila, akola
  * B: a dugar; 2010-06-08; M; 6371909084
