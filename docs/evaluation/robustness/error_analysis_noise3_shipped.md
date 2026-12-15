# Evaluation and error analysis: dev partition

Model `lgbm-1178755e`; thresholds {'t_link': 0.56, 't_merge': 0.56, 't_review_low': 0.306, 't_review_high': 0.9, 'dev_f1': 0.9982092108848835}. 12,129 records, 24,299 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 0.9992 | 0.2388 | **0.3855** |
| E1 hand-weighted similarity rules | 0.9430 | 0.8380 | **0.8874** |
| Model, connected components | 0.9762 | 0.9834 | **0.9798** |
| Model + consistent clustering (shipped) | 0.9969 | 0.9783 | **0.9875** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.3855 [0.3713, 0.3999]
* E1: 0.8874 [0.8777, 0.8965]
* model, components: 0.9798 [0.9742, 0.9852]
* model + consistent clustering: 0.9875 [0.9850, 0.9902]

## What human review buys

458 candidate pairs fall inside the review band [0.306, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9969 | 0.9783 | 0.9875 |
| 10 | 0.04% | 0.9975 | 0.9784 | 0.9879 |
| 25 | 0.10% | 0.9977 | 0.9786 | 0.9880 |
| 50 | 0.21% | 0.9983 | 0.9794 | 0.9888 |
| 100 | 0.41% | 0.9987 | 0.9805 | 0.9895 |
| 200 | 0.82% | 0.9987 | 0.9808 | 0.9896 |
| 400 | 1.65% | 0.9990 | 0.9815 | 0.9901 |
| 458 | 1.88% | 0.9993 | 0.9821 | 0.9906 |

## Blocking

Recall of the candidate set: **0.9577** (15,445 true pairs, 24,299 candidates, reduction ratio 0.99967).

| pass | pairs | recall alone | precision alone | found only by this pass |
|---|---|---|---|---|
| B1 | 13,202 | 0.6254 | 0.7316 | 124 |
| B2 | 7,115 | 0.4592 | 0.9968 | 3 |
| B3 | 8,635 | 0.3857 | 0.6899 | 267 |
| B4 | 3,918 | 0.2010 | 0.7925 | 60 |
| B5 | 360 | 0.0054 | 0.2333 | 84 |
| B6 | 8,570 | 0.5367 | 0.9672 | 356 |
| B7 | 10,552 | 0.6460 | 0.9456 | 126 |
| B8 | 936 | 0.0592 | 0.9765 | 87 |
| B9 | 0 | 0.0000 | 0.0000 | 0 |
| B10 | 10,997 | 0.6905 | 0.9698 | 163 |
| B11 | 10,477 | 0.5310 | 0.7829 | 332 |

## What the model gets wrong

47 false-positive pairs and 335 false-negative pairs, out of 15,445 true pairs.

### False positives: who gets merged by mistake

* **twin**: 27
* **family**: 11
* **different household**: 4
* **twin + same name**: 4
* **jr_sr**: 1

### False negatives: why a true pair was missed

* **not proposed by blocking**: 233
* **scored below threshold**: 67
* **scored above threshold but split by clustering**: 35

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 262 | 78% | 3.40% |
| addr_missing | 170 | 51% | 3.99% |
| family_typo | 166 | 50% | 4.42% |
| initial_given | 164 | 49% | 5.15% |
| member_missing | 141 | 42% | 3.71% |
| dob_missing | 130 | 39% | 8.09% |
| old_address | 103 | 31% | 3.35% |
| nickname | 94 | 28% | 3.38% |
| placeholder | 92 | 27% | 6.92% |
| dob_year | 83 | 25% | 9.03% |
| addr_typo | 72 | 21% | 2.67% |
| family_phonetic | 62 | 19% | 5.05% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| PHARM / PHARM | 74 | 9 |
| HOSP / PHARM | 39 | 15 |
| CLINIC / PHARM | 40 | 11 |
| CLINIC / CLINIC | 46 | 0 |
| CLINIC / HOSP | 33 | 6 |
| HOSP / HOSP | 32 | 4 |
| CLAIMS / PHARM | 21 | 1 |
| CLAIMS / HOSP | 19 | 0 |
| CLAIMS / CLINIC | 17 | 0 |
| CLAIMS / CLAIMS | 14 | 1 |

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
