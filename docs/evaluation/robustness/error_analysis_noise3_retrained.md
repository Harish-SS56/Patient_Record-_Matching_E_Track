# Evaluation and error analysis: dev partition

Model `lgbm-2f0f138e`; thresholds {'t_link': 0.52, 't_merge': 0.52, 't_review_low': 0.121, 't_review_high': 0.9, 'dev_f1': 0.9838488197214412}. 12,129 records, 22,224 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 0.9992 | 0.2388 | **0.3855** |
| E1 hand-weighted similarity rules | 0.9428 | 0.8358 | **0.8861** |
| Model, connected components | 0.9703 | 0.9770 | **0.9736** |
| Model + consistent clustering (shipped) | 0.9937 | 0.9742 | **0.9838** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.3855 [0.3713, 0.3999]
* E1: 0.8861 [0.8765, 0.8951]
* model, components: 0.9736 [0.9672, 0.9807]
* model + consistent clustering: 0.9838 [0.9804, 0.9872]

## What human review buys

536 candidate pairs fall inside the review band [0.121, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9937 | 0.9742 | 0.9839 |
| 10 | 0.04% | 0.9945 | 0.9743 | 0.9843 |
| 25 | 0.11% | 0.9953 | 0.9749 | 0.9850 |
| 50 | 0.22% | 0.9960 | 0.9749 | 0.9853 |
| 100 | 0.45% | 0.9981 | 0.9755 | 0.9867 |
| 200 | 0.90% | 0.9984 | 0.9762 | 0.9872 |
| 400 | 1.80% | 0.9993 | 0.9763 | 0.9877 |
| 536 | 2.41% | 0.9993 | 0.9766 | 0.9878 |

## Blocking

Recall of the candidate set: **0.9321** (15,445 true pairs, 22,224 candidates, reduction ratio 0.99970).

| pass | pairs | recall alone | precision alone | found only by this pass |
|---|---|---|---|---|
| B1 | 13,202 | 0.6254 | 0.7316 | 182 |
| B2 | 7,087 | 0.4574 | 0.9968 | 3 |
| B3 | 8,635 | 0.3857 | 0.6899 | 594 |
| B4 | 3,918 | 0.2010 | 0.7925 | 180 |
| B5 | 690 | 0.0188 | 0.4203 | 290 |
| B6 | 8,546 | 0.5351 | 0.9671 | 732 |
| B7 | 10,552 | 0.6460 | 0.9456 | 260 |
| B8 | 943 | 0.0596 | 0.9767 | 442 |

## What the model gets wrong

95 false-positive pairs and 399 false-negative pairs, out of 15,445 true pairs.

### False positives: who gets merged by mistake

* **twin**: 77
* **family**: 10
* **different household**: 5
* **twin + same name**: 3

### False negatives: why a true pair was missed

* **not proposed by blocking**: 351
* **scored below threshold**: 27
* **scored above threshold but split by clustering**: 21

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 327 | 82% | 4.24% |
| initial_given | 207 | 52% | 6.50% |
| family_typo | 206 | 52% | 5.49% |
| addr_missing | 188 | 47% | 4.41% |
| dob_missing | 173 | 43% | 10.77% |
| member_missing | 171 | 43% | 4.50% |
| swapped_names | 106 | 27% | 5.64% |
| given_typo | 104 | 26% | 3.82% |
| dob_year | 101 | 25% | 10.99% |
| old_address | 94 | 24% | 3.06% |
| placeholder | 86 | 22% | 6.47% |
| addr_typo | 79 | 20% | 2.93% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| PHARM / PHARM | 83 | 6 |
| CLINIC / CLINIC | 84 | 2 |
| CLINIC / PHARM | 44 | 19 |
| HOSP / PHARM | 40 | 15 |
| CLAIMS / PHARM | 23 | 23 |
| HOSP / HOSP | 31 | 13 |
| CLINIC / HOSP | 28 | 9 |
| CLAIMS / CLAIMS | 24 | 3 |
| CLAIMS / CLINIC | 25 | 2 |
| CLAIMS / HOSP | 17 | 3 |

### Most confident false positives

* score 0.997, noise: family_phonetic, initial_given, member_missing, old_phone, phone_missing
  * A: aadhya randhawah; 1966-02-06; F; 19 dube zila, jaipur
  * B: a randhawa; 1966-02-06; F; 6667856185; 19 dube zila, jaipur
* score 0.997, noise: family_phonetic, initial_given, member_missing, old_phone, phone_missing
  * A: aadhya randhawah; 1966-02-06; F; 19 dube zila, jaipur
  * B: a randhawa; 1966-02-06; F; 6667856185; 19 dube zila, jaipur
* score 0.997, noise: addr_typo, initial_given, phone_missing
  * A: jeremy bond; 2026-08-27; M; 3327732487
  * B: j bond; 2026-08-27; M
* score 0.997, noise: given_phonetic, initial_given, phone_missing
  * A: jeremie bond; 2026-08-27; M; 3327732487; 1116 joseph stream, east crystal
  * B: j bond; 2026-08-27; M
* score 0.997, noise: addr_missing, initial_given
  * A: c hartman; 2024-12-06; M; 8228098397
  * B: charles hartman; 2024-12-06; M; 8228098397
* score 0.995, noise: dob_missing, placeholder, swapped_names
  * A: mani lipika; F; 9732778605; 185 puri chowk, srikakulam
  * B: mani lila; F; 9732778605; 185 puri chowk, srikakulam

### Highest-scoring false negatives

* score 0.997, noise: addr_missing, initial_given, phone_missing
  * A: jack bond; 2026-08-27; M; 7358408877
  * B: j bond; 2026-08-27; M
* score 0.997, noise: initial_given, phone_missing
  * A: jack bond; 2026-08-27; M; 7358408877
  * B: j bond; 2026-08-27; M
* score 0.995, noise: dob_missing, initial_given
  * A: l carter; 1967-10-23; F; 2757485360; 1483 rasmussen route, lake linda
  * B: lori carter; F; 2757485360; 1483 rasmussen route, lake linda
* score 0.995, noise: initial_given, phone_missing
  * A: jack bond; 2026-08-27; M; 7358408877; 1116 joseph stream, east crystal
  * B: j bond; 2026-08-27; M
* score 0.987, noise: dob_missing, given_typo, old_address, placeholder, swapped_names
  * A: mani illa; 2021-05-08; F; 9732778605; flat 66f suri st, srikakulam
  * B: mani lila; F; 9732778605; 185 puri chowk, srikakulam
* score 0.966, noise: addr_missing, dob_missing, nickname, old_address
  * A: jenny weber; 1999-09-12; F; 6505 duran isle, collinston
  * B: jenny weber; F
