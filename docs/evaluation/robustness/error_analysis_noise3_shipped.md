# Evaluation and error analysis: dev partition

Model `lgbm-1178755e`; thresholds {'t_link': 0.56, 't_merge': 0.56, 't_review_low': 0.306, 't_review_high': 0.9, 'dev_f1': 0.9982092108848835}. 12,129 records, 22,224 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 0.9992 | 0.2388 | **0.3855** |
| E1 hand-weighted similarity rules | 0.9428 | 0.8358 | **0.8861** |
| Model, connected components | 0.9784 | 0.9753 | **0.9769** |
| Model + consistent clustering (shipped) | 0.9970 | 0.9707 | **0.9837** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.3855 [0.3713, 0.3999]
* E1: 0.8861 [0.8765, 0.8951]
* model, components: 0.9769 [0.9713, 0.9820]
* model + consistent clustering: 0.9837 [0.9808, 0.9867]

## What human review buys

415 candidate pairs fall inside the review band [0.306, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9970 | 0.9707 | 0.9837 |
| 10 | 0.04% | 0.9970 | 0.9707 | 0.9837 |
| 25 | 0.11% | 0.9979 | 0.9709 | 0.9842 |
| 50 | 0.22% | 0.9979 | 0.9715 | 0.9845 |
| 100 | 0.45% | 0.9987 | 0.9728 | 0.9856 |
| 200 | 0.90% | 0.9988 | 0.9732 | 0.9858 |
| 400 | 1.80% | 0.9991 | 0.9740 | 0.9864 |
| 415 | 1.87% | 0.9991 | 0.9740 | 0.9864 |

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

45 false-positive pairs and 453 false-negative pairs, out of 15,445 true pairs.

### False positives: who gets merged by mistake

* **twin**: 27
* **family**: 10
* **different household**: 4
* **twin + same name**: 4

### False negatives: why a true pair was missed

* **not proposed by blocking**: 355
* **scored below threshold**: 67
* **scored above threshold but split by clustering**: 31

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 357 | 79% | 4.63% |
| family_typo | 227 | 50% | 6.05% |
| initial_given | 204 | 45% | 6.40% |
| addr_missing | 204 | 45% | 4.79% |
| member_missing | 191 | 42% | 5.02% |
| dob_missing | 167 | 37% | 10.40% |
| dob_year | 118 | 26% | 12.84% |
| given_typo | 115 | 25% | 4.22% |
| old_address | 106 | 23% | 3.45% |
| nickname | 106 | 23% | 3.81% |
| swapped_names | 105 | 23% | 5.58% |
| placeholder | 104 | 23% | 7.82% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| PHARM / PHARM | 94 | 8 |
| CLINIC / CLINIC | 89 | 0 |
| HOSP / PHARM | 45 | 15 |
| CLINIC / PHARM | 46 | 10 |
| HOSP / HOSP | 46 | 4 |
| CLINIC / HOSP | 38 | 6 |
| CLAIMS / CLINIC | 26 | 0 |
| CLAIMS / CLAIMS | 24 | 1 |
| CLAIMS / PHARM | 23 | 1 |
| CLAIMS / HOSP | 22 | 0 |

### Most confident false positives

* score 0.999, noise: addr_missing, initial_given
  * A: c hartman; 2024-12-06; M; 8228098397
  * B: charles hartman; 2024-12-06; M; 8228098397
* score 0.998, noise: dob_missing, placeholder, swapped_names
  * A: mani lipika; F; 9732778605; 185 puri chowk, srikakulam
  * B: mani lila; F; 9732778605; 185 puri chowk, srikakulam
* score 0.998, noise: addr_missing, family_typo, gender_missing, initial_given, member_missing, phone_missing
  * A: z Z wadhaw; 1975-07-06
  * B: z wadhwa; 1975-07-06; F; 8263086730; flat 1e kuruvilla zila, mau
* score 0.998, noise: initial_given, old_phone, phone_missing
  * A: a randhawa; 1966-02-06; F; 19 dube zila, jaipur
  * B: a randhawa; 1966-02-06; F; 6667856185; 19 dube zila, jaipur
* score 0.995, noise: addr_missing, dob_missing, placeholder, swapped_names
  * A: lipika mani; F; 9732778605
  * B: mani lila; F; 9732778605; 185 puri chowk, srikakulam
* score 0.995, noise: addr_missing, family_typo, initial_given, phone_missing
  * A: d johal; 1998-04-17; M; 9640957841; h no 163 51 srinivasan cir, bellary
  * B: d jonal; 1998-04-17; M

### Highest-scoring false negatives

* score 0.998, noise: given_phonetic, member_typo, old_phone
  * A: jennifer ellis; 1969-09-25; F; 3576358592; 204 poole views, taylortown
  * B: jenifer ellis; 1969-09-25; F; 3576358592; 204 poole views, taylortown
* score 0.998, noise: family_typo, maiden_name, old_address
  * A: sandy hapmton; 1983-02-10; F; 3983980214; 2966 diaz lodge, port susanton
  * B: sandy bishop; 1983-02-10; F; 3983980214; 9052 haley summit, port kennethbury
* score 0.998, noise: addr_missing, initial_given
  * A: c hartman; 2024-12-06; M; 8228098397
  * B: colin hartman; 2024-12-06; M; 8228098397
* score 0.998, noise: dob_year, gender_missing, given_typo, member_typo, old_address
  * A: james morgan; 1959-04-05; M; 6928768357; 1629 wallace ridge, keithland
  * B: jamss morgan; 1995-04-05; 6928768357
* score 0.998, noise: dob_year, gender_missing, given_typo, member_typo, old_address
  * A: james morgan; 1959-04-05; M; 6928768357; 1629 wallace ridge, keithland
  * B: jamss morgan; 1995-04-05; 6928768357
* score 0.998, noise: dob_missing, initial_given
  * A: l carter; 1967-10-23; F; 2757485360; 1483 rasmussen route, lake linda
  * B: lori carter; F; 2757485360; 1483 rasmussen route, lake linda
