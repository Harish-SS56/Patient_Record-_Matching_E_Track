# Evaluation and error analysis: dev partition

Model `lgbm-1178755e`; thresholds {'t_link': 0.56, 't_merge': 0.56, 't_review_low': 0.306, 't_review_high': 0.9, 'dev_f1': 0.9982092108848835}. 20,220 records, 48,349 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 0.9999 | 0.5783 | **0.7328** |
| E1 hand-weighted similarity rules | 0.9749 | 0.9527 | **0.9637** |
| Model, connected components | 0.9931 | 0.9979 | **0.9955** |
| Model + consistent clustering (shipped) | 0.9990 | 0.9974 | **0.9982** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.7328 [0.7233, 0.7417]
* E1: 0.9637 [0.9592, 0.9677]
* model, components: 0.9955 [0.9938, 0.9972]
* model + consistent clustering: 0.9982 [0.9975, 0.9989]

## What human review buys

163 candidate pairs fall inside the review band [0.306, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9990 | 0.9974 | 0.9982 |
| 10 | 0.02% | 0.9992 | 0.9976 | 0.9984 |
| 25 | 0.05% | 0.9994 | 0.9977 | 0.9986 |
| 50 | 0.10% | 0.9994 | 0.9979 | 0.9987 |
| 100 | 0.21% | 0.9994 | 0.9981 | 0.9987 |
| 163 | 0.34% | 0.9998 | 0.9981 | 0.9989 |

## Blocking

Recall of the candidate set: **0.9939** (25,707 true pairs, 48,349 candidates, reduction ratio 0.99976).

| pass | pairs | recall alone | precision alone | found only by this pass |
|---|---|---|---|---|
| B1 | 32,966 | 0.8510 | 0.6636 | 32 |
| B2 | 19,474 | 0.7536 | 0.9948 | 1 |
| B3 | 25,433 | 0.7101 | 0.7178 | 341 |
| B4 | 11,119 | 0.3070 | 0.7099 | 56 |
| B5 | 273 | 0.0025 | 0.2344 | 64 |
| B6 | 21,017 | 0.7967 | 0.9745 | 322 |
| B7 | 23,845 | 0.8614 | 0.9287 | 57 |
| B8 | 849 | 0.0317 | 0.9611 | 221 |
| B9 | 0 | 0.0000 | 0.0000 | 0 |

## What the model gets wrong

26 false-positive pairs and 66 false-negative pairs, out of 25,707 true pairs.

### False positives: who gets merged by mistake

* **twin**: 22
* **jr_sr + same name**: 4

### False negatives: why a true pair was missed

* **not proposed by blocking**: 40
* **scored below threshold**: 21
* **scored above threshold but split by clustering**: 5

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| initial_given | 30 | 45% | 1.48% |
| phone_missing | 24 | 36% | 0.48% |
| dob_missing | 20 | 30% | 2.32% |
| dob_year | 19 | 29% | 3.27% |
| family_typo | 19 | 29% | 0.87% |
| addr_missing | 18 | 27% | 0.72% |
| given_typo | 16 | 24% | 0.84% |
| phone_typo | 15 | 23% | 1.43% |
| swapped_names | 15 | 23% | 1.27% |
| old_address | 14 | 21% | 0.30% |
| addr_typo | 13 | 20% | 0.67% |
| placeholder | 12 | 18% | 1.53% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| HOSP / PHARM | 12 | 8 |
| CLINIC / PHARM | 13 | 4 |
| PHARM / PHARM | 16 | 1 |
| CLINIC / CLINIC | 8 | 2 |
| CLINIC / HOSP | 9 | 1 |
| HOSP / HOSP | 0 | 9 |
| CLAIMS / PHARM | 3 | 1 |
| CLAIMS / HOSP | 3 | 0 |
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
