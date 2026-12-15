# Evaluation and error analysis: test partition

Model `lgbm-1178755e`; thresholds {'t_link': 0.56, 't_merge': 0.56, 't_review_low': 0.306, 't_review_high': 0.9, 'dev_f1': 0.9982092108848835}. 40,555 records, 124,216 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 1.0000 | 0.5713 | **0.7271** |
| E1 hand-weighted similarity rules | 0.9759 | 0.9561 | **0.9659** |
| Model, connected components | 0.9926 | 0.9985 | **0.9955** |
| Model + consistent clustering (shipped) | 0.9990 | 0.9974 | **0.9982** |

## Blocking

Recall of the candidate set: **0.9946** (52,186 true pairs, 124,216 candidates, reduction ratio 0.99985).

| pass | pairs | recall alone | precision alone | found only by this pass |
|---|---|---|---|---|
| B1 | 83,976 | 0.8507 | 0.5287 | 49 |
| B2 | 39,003 | 0.7450 | 0.9967 | 0 |
| B3 | 52,113 | 0.7108 | 0.7118 | 741 |
| B4 | 28,511 | 0.3011 | 0.5511 | 90 |
| B5 | 727 | 0.0013 | 0.0935 | 68 |
| B6 | 43,048 | 0.7906 | 0.9584 | 637 |
| B7 | 49,387 | 0.8573 | 0.9058 | 75 |
| B8 | 1,876 | 0.0336 | 0.9344 | 359 |

## What the model gets wrong

51 false-positive pairs and 135 false-negative pairs, out of 52,186 true pairs.

### False positives: who gets merged by mistake

* **twin**: 50
* **family**: 1

### False negatives: why a true pair was missed

* **not proposed by blocking**: 70
* **scored below threshold**: 37
* **scored above threshold but split by clustering**: 28

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 71 | 53% | 0.68% |
| swapped_names | 45 | 33% | 1.94% |
| old_address | 36 | 27% | 0.38% |
| nickname | 36 | 27% | 0.78% |
| initial_given | 33 | 24% | 0.78% |
| given_typo | 33 | 24% | 0.83% |
| addr_missing | 32 | 24% | 0.64% |
| dob_missing | 30 | 22% | 1.78% |
| member_missing | 27 | 20% | 0.58% |
| old_phone | 23 | 17% | 0.54% |
| family_typo | 23 | 17% | 0.54% |
| dob_year | 19 | 14% | 1.55% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| PHARM / PHARM | 35 | 16 |
| CLAIMS / PHARM | 13 | 8 |
| HOSP / PHARM | 16 | 3 |
| CLINIC / HOSP | 12 | 6 |
| CLAIMS / CLINIC | 4 | 13 |
| HOSP / HOSP | 16 | 1 |
| CLAIMS / HOSP | 11 | 3 |
| CLINIC / CLINIC | 11 | 1 |
| CLAIMS / CLAIMS | 9 | 0 |
| CLINIC / PHARM | 8 | 0 |

### Most confident false positives

* score 1.000, noise: initial_given
  * A: k ben; 2025-07-15; M; 94 6 goswami st, bidhannagar
  * B: kiaan ben; 2025-07-15; M; 7896036648; 94 6 goswami st, bidhannagar
* score 1.000, noise: initial_given, phone_missing
  * A: k ben; 2025-07-15; M; 94 6 goswami st, bidhannagar
  * B: kiaan ben; 2025-07-15; M; 94 6 goswami st, bidhannagar
* score 0.999, noise: initial_given
  * A: k ben; 2025-07-15; M; 94 6 goswami st, bidhannagar
  * B: kiaan ben; 2025-07-15; M; 7896036648; 94 6 goswami st, bidhannagar
* score 0.999, noise: initial_given
  * A: k ben; 2025-07-15; M; 94 6 goswami st, bidhannagar
  * B: kiaan ben; 2025-07-15; M; 7896036648; 94 6 goswami st, bidhannagar
* score 0.998, noise: member_missing, nickname, swapped_names
  * A: cummings matt; 1984-05-04; M; 3427319818; 1091 george shoal, west hannah
  * B: mathew cummings; 1984-05-04; M; 3427319818; 1091 george shoal, west hannah
* score 0.998, noise: family_typo, initial_given, old_address
  * A: scott cornad; 2016-09-14; M; 9743451965; 2612 sanders forks, greenport
  * B: s conrad; 2016-09-14; M; 9743451965

### Highest-scoring false negatives

* score 1.000, noise: nickname, swapped_names
  * A: jack thomas; 1980-12-08; M; 2277440224; 6230 tina valleys, jenniferport
  * B: thomas jack; 1980-12-08; M; 2277440224; 6230 tina valleys, jenniferport
* score 0.999, noise: dob_swap_dm, family_typo, given_typo, phone_missing
  * A: kriisten garrett; 1998-05-10; F; 4283 hernandez brook, olivershire
  * B: kristen garrtt; 1998-10-05; F; 2379019874; 4283 hernandez brook, olivershire
* score 0.998, noise: maiden_name, phone_missing
  * A: darika M sharma; 1994-07-23; F; 35 15 dalia pth, bardhaman
  * B: darika bedi; 1994-07-23; F; 6024253226; 35 15 dalia pth, bardhaman
* score 0.998, noise: addr_missing, dob_day, dob_missing, swapped_names
  * A: falan hayer; 2014-08-12; M; 9441296846; 128 10 mandal marg, sangli miraj kupwad
  * B: hayer falan; M; 9441296846
* score 0.998, noise: dob_day, family_phonetic, given_typo
  * A: daiel glen; 1983-07-10; M; 3507702694; 2875 clark village, north julieshire
  * B: daniel glenn; 1983-07-09; M; 3507702694; 2875 clark village, north julieshire
* score 0.998, noise: addr_missing, given_typo, phone_missing
  * A: michael bell; 2019-07-08; M; 2442878694; 3955 aguilar island, fullerberg
  * B: michale bell; 2019-07-08; M
