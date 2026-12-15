# Evaluation and error analysis: dev partition

Model `lgbm-1178755e`; thresholds {'t_link': 0.56, 't_merge': 0.56, 't_review_low': 0.306, 't_review_high': 0.9, 'dev_f1': 0.9982092108848835}. 12,091 records, 23,705 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 0.9998 | 0.3602 | **0.5296** |
| E1 hand-weighted similarity rules | 0.9545 | 0.9212 | **0.9376** |
| Model, connected components | 0.9786 | 0.9923 | **0.9854** |
| Model + consistent clustering (shipped) | 0.9985 | 0.9906 | **0.9946** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.5296 [0.5164, 0.5472]
* E1: 0.9376 [0.9304, 0.9445]
* model, components: 0.9854 [0.9794, 0.9906]
* model + consistent clustering: 0.9946 [0.9930, 0.9961]

## What human review buys

250 candidate pairs fall inside the review band [0.306, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9985 | 0.9906 | 0.9946 |
| 10 | 0.04% | 0.9985 | 0.9906 | 0.9946 |
| 25 | 0.10% | 0.9989 | 0.9906 | 0.9948 |
| 50 | 0.21% | 0.9994 | 0.9908 | 0.9951 |
| 100 | 0.42% | 0.9994 | 0.9913 | 0.9953 |
| 200 | 0.84% | 0.9995 | 0.9915 | 0.9955 |
| 250 | 1.05% | 0.9997 | 0.9915 | 0.9956 |

## Blocking

Recall of the candidate set: **0.9737** (15,493 true pairs, 23,705 candidates, reduction ratio 0.99968).

| pass | pairs | recall alone | precision alone | found only by this pass |
|---|---|---|---|---|
| B1 | 14,912 | 0.7316 | 0.7601 | 72 |
| B2 | 8,912 | 0.5742 | 0.9982 | 7 |
| B3 | 11,334 | 0.5249 | 0.7176 | 479 |
| B4 | 4,787 | 0.2434 | 0.7878 | 88 |
| B5 | 480 | 0.0089 | 0.2875 | 138 |
| B6 | 10,350 | 0.6498 | 0.9727 | 472 |
| B7 | 11,972 | 0.7385 | 0.9557 | 104 |
| B8 | 909 | 0.0548 | 0.9340 | 319 |

## What the model gets wrong

23 false-positive pairs and 145 false-negative pairs, out of 15,493 true pairs.

### False positives: who gets merged by mistake

* **twin**: 13
* **family + same name**: 4
* **twin + same name**: 2
* **different household**: 2
* **family**: 2

### False negatives: why a true pair was missed

* **not proposed by blocking**: 110
* **scored below threshold**: 23
* **scored above threshold but split by clustering**: 12

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 96 | 66% | 1.76% |
| dob_missing | 69 | 48% | 6.19% |
| initial_given | 66 | 46% | 2.95% |
| family_typo | 55 | 38% | 2.28% |
| given_typo | 47 | 32% | 2.31% |
| addr_missing | 47 | 32% | 1.59% |
| member_missing | 44 | 30% | 1.80% |
| nickname | 34 | 23% | 1.40% |
| addr_typo | 32 | 22% | 1.63% |
| swapped_names | 31 | 21% | 2.27% |
| dob_year | 31 | 21% | 4.92% |
| placeholder | 25 | 17% | 2.58% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| PHARM / PHARM | 38 | 6 |
| CLINIC / CLINIC | 24 | 2 |
| CLINIC / PHARM | 21 | 5 |
| HOSP / PHARM | 17 | 6 |
| CLAIMS / PHARM | 10 | 4 |
| CLAIMS / CLINIC | 8 | 0 |
| HOSP / HOSP | 8 | 0 |
| CLINIC / HOSP | 7 | 0 |
| CLAIMS / CLAIMS | 6 | 0 |
| CLAIMS / HOSP | 6 | 0 |

### Most confident false positives

* score 0.999, noise: nickname, placeholder
  * A: tim king; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: tim king; M; 2616560862; 984 carmen field, west ryan
* score 0.998, noise: family_typo, nickname, placeholder
  * A: tim kking; 2020-12-14; M; 2616560862; 984 carmen field, west ryan
  * B: tim king; M; 2616560862; 984 carmen field, west ryan
* score 0.998, noise: nickname, placeholder
  * A: tim king; M; 2616560862; 984 carmen field, west ryan
  * B: tim king; 2020-12-14; M; 2616560862
* score 0.998, noise: nickname
  * A: hari verma; 1998-03-03; M; 7872120850; 116 2 handa chowk, ongole
  * B: hardik verma; 1998-03-03; M; 7872120850; 116 2 handa chowk, ongole
* score 0.995, noise: initial_given, old_address, phone_missing
  * A: rebecca gardner; 2018-09-06; F; 1364 douglas alley, monicaberg
  * B: r gardner; 2018-09-06; F; 2113518222; 6430 erik pl, monicaberg
* score 0.973, noise: family_typo, gender_missing, initial_given, nickname, phone_missing
  * A: tom johsnton; 2024-01-13; M; 9339612406; 1056 hayes station, south kenneth
  * B: t johnston; 2024-01-13; 1056 hayes station, south kenneth

### Highest-scoring false negatives

* score 0.998, noise: family_phonetic, nickname, phone_missing
  * A: tony roberson; 1989-02-07; M; 7533782591; 749 michelle ave, south michelle
  * B: anthony robersen; 1989-02-07; M
* score 0.998, noise: addr_typo, dob_missing, member_missing, phone_missing
  * A: drew horton; 1966-01-23; M; 8009691543; 872 rice st, south traceyfurt
  * B: drew horton; M; 872 rice stret, south traceyfurt
* score 0.998, noise: addr_typo, dob_missing, member_missing, phone_missing
  * A: drew horton; M; 872 rice stret, south traceyfurt
  * B: drew horton; M; 8009691543; 872 rice st, south traceyfurt
* score 0.998, noise: family_phonetic, old_address, old_phone
  * A: corey A wilsen; 1974-12-16; M; 8804538435; 2511 dawn station, port kaylashire
  * B: corey wilson; 1974-12-16; M; 7325903502; 5836 karen curve, south brandon
* score 0.998, noise: addr_missing, dob_day, family_typo, given_typo, phone_missing, placeholder, swapped_names
  * A: alwar jevin; 1956-08-18; M
  * B: kevin talwar; 1956-08-19; M; 99 chaudhari cir, sasaram
* score 0.995, noise: addr_typo, family_phonetic, nickname, phone_missing
  * A: tony roberson; 1989-02-07; M; 7533782591; 749 michelle ave, south michelle
  * B: anthony robersen; 1989-02-07; M
