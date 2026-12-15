# Evaluation and error analysis: dev partition

Model `lgbm-1178755e`; thresholds {'t_link': 0.56, 't_merge': 0.56, 't_review_low': 0.306, 't_review_high': 0.9, 'dev_f1': 0.9982092108848835}. 11,982 records, 24,513 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 1.0000 | 0.4417 | **0.6127** |
| E1 hand-weighted similarity rules | 0.9661 | 0.9503 | **0.9582** |
| Model, connected components | 0.9924 | 0.9955 | **0.9939** |
| Model + consistent clustering (shipped) | 0.9992 | 0.9942 | **0.9967** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.6127 [0.5995, 0.6265]
* E1: 0.9582 [0.9527, 0.9636]
* model, components: 0.9939 [0.9902, 0.9966]
* model + consistent clustering: 0.9967 [0.9954, 0.9980]

## What human review buys

125 candidate pairs fall inside the review band [0.306, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9992 | 0.9942 | 0.9967 |
| 10 | 0.04% | 0.9992 | 0.9944 | 0.9968 |
| 25 | 0.10% | 0.9992 | 0.9945 | 0.9969 |
| 50 | 0.20% | 0.9992 | 0.9948 | 0.9970 |
| 100 | 0.41% | 0.9994 | 0.9951 | 0.9972 |
| 125 | 0.51% | 0.9994 | 0.9951 | 0.9972 |

## Blocking

Recall of the candidate set: **0.9865** (15,421 true pairs, 24,513 candidates, reduction ratio 0.99966).

| pass | pairs | recall alone | precision alone | found only by this pass |
|---|---|---|---|---|
| B1 | 15,837 | 0.7868 | 0.7661 | 40 |
| B2 | 10,136 | 0.6567 | 0.9991 | 3 |
| B3 | 13,608 | 0.6197 | 0.7023 | 397 |
| B4 | 5,171 | 0.2742 | 0.8176 | 60 |
| B5 | 308 | 0.0042 | 0.2110 | 65 |
| B6 | 11,169 | 0.7087 | 0.9785 | 298 |
| B7 | 12,861 | 0.7988 | 0.9579 | 65 |
| B8 | 737 | 0.0473 | 0.9891 | 207 |

## What the model gets wrong

12 false-positive pairs and 90 false-negative pairs, out of 15,421 true pairs.

### False positives: who gets merged by mistake

* **twin**: 8
* **family**: 3
* **family + same name**: 1

### False negatives: why a true pair was missed

* **not proposed by blocking**: 62
* **scored below threshold**: 15
* **scored above threshold but split by clustering**: 13

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 58 | 64% | 1.35% |
| initial_given | 31 | 34% | 1.73% |
| nickname | 26 | 29% | 1.23% |
| member_missing | 24 | 27% | 1.15% |
| swapped_names | 24 | 27% | 2.18% |
| given_typo | 23 | 26% | 1.41% |
| dob_missing | 22 | 24% | 2.96% |
| old_address | 21 | 23% | 0.70% |
| family_typo | 21 | 23% | 1.05% |
| placeholder | 20 | 22% | 3.45% |
| phone_typo | 20 | 22% | 2.28% |
| addr_missing | 18 | 20% | 0.78% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| PHARM / PHARM | 25 | 4 |
| CLINIC / CLINIC | 13 | 0 |
| HOSP / HOSP | 9 | 2 |
| CLINIC / PHARM | 8 | 2 |
| CLAIMS / CLINIC | 9 | 0 |
| CLINIC / HOSP | 5 | 3 |
| CLAIMS / PHARM | 7 | 0 |
| HOSP / PHARM | 6 | 1 |
| CLAIMS / CLAIMS | 5 | 0 |
| CLAIMS / HOSP | 3 | 0 |

### Most confident false positives

* score 0.999, noise: member_missing, old_address, placeholder, swapped_names
  * A: agarwal harini; 2010-08-30; F; 9099804582
  * B: agarwal harita; 2010-08-30; F; 9099804582; h no 134 50 chand ganj, aligarh
* score 0.998, noise: dob_missing, gender_missing, initial_given, phone_missing
  * A: b atwal; 8829938188; 224 16 shenoy, warangal
  * B: b atwal; 1979-11-29; F; 224 16 shenoy, warangal
* score 0.998, noise: dob_day, initial_given, swapped_names
  * A: r herrera; 1968-04-15; M; 6737528542; 710 john heights, east chrisfort
  * B: herrera randy; 1968-04-16; M; 6737528542; 710 john heights, east chrisfort
* score 0.995, noise: family_phonetic, old_address, placeholder, swapped_names
  * A: agarwal harini; 2010-08-30; F; 9099804582
  * B: harita agarval; 2010-08-30; F; 9099804582; h no 134 50 chand ganj, aligarh
* score 0.995, noise: addr_missing, initial_given, member_missing, phone_missing
  * A: erica white; 2025-06-22; F; 503 victoria summit, new sheryl
  * B: e white; 2025-06-22; F
* score 0.995, noise: addr_missing, initial_given, member_missing, phone_missing
  * A: erica white; 2025-06-22; F; 503 victoria summit, new sheryl
  * B: e white; 2025-06-22; F

### Highest-scoring false negatives

* score 0.998, noise: dob_missing, gender_missing, initial_given
  * A: brijesh atwal; 1980-03-02; M; 8829938188; 224 16 shenoy, warangal
  * B: b atwal; 8829938188; 224 16 shenoy, warangal
* score 0.998, noise: dob_missing, gender_missing, given_phonetic, initial_given
  * A: b atwal; 8829938188; 224 16 shenoy, warangal
  * B: brijes atwal; 1980-03-02; M; 8829938188; 224 16 shenoy, warangal
* score 0.998, noise: addr_missing, nickname, phone_missing
  * A: drew lewis; 2015-09-28; M; 4619849659; 451 martinez glen, lake jeff
  * B: andy lewis; 2015-09-28; M
* score 0.998, noise: maiden_name, swapped_names
  * A: robin garcia; 1993-09-04; F; 2152339067; 6328 benjamin circles, knightmouth
  * B: snyder robin; 1993-09-04; F; 2152339067; 6328 benjamin circles, knightmouth
* score 0.998, noise: given_typo, nickname, phone_missing
  * A: michal barker; 1968-11-06; M; 2349 mckenzie divide, alexanderland
  * B: mike K barker; 1968-11-06; M; 3707394543; 2349 mckenzie divide, alexanderland
* score 0.998, noise: dob_missing, gender_missing, initial_given
  * A: b atwal; 8829938188; 224 16 shenoy, warangal
  * B: brijesh atwal; 1980-03-02; M; 8829938188; 224 16 shenoy, warangal
