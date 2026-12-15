# Evaluation and error analysis: dev partition

Model `lgbm-1178755e`; thresholds {'t_link': 0.56, 't_merge': 0.56, 't_review_low': 0.306, 't_review_high': 0.9, 'dev_f1': 0.9982092108848835}. 11,982 records, 26,323 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 1.0000 | 0.4417 | **0.6127** |
| E1 hand-weighted similarity rules | 0.9659 | 0.9514 | **0.9586** |
| Model, connected components | 0.9870 | 0.9983 | **0.9926** |
| Model + consistent clustering (shipped) | 0.9991 | 0.9970 | **0.9980** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.6127 [0.5995, 0.6265]
* E1: 0.9586 [0.9524, 0.9647]
* model, components: 0.9926 [0.9883, 0.9961]
* model + consistent clustering: 0.9980 [0.9971, 0.9990]

## What human review buys

170 candidate pairs fall inside the review band [0.306, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9991 | 0.9970 | 0.9980 |
| 10 | 0.04% | 0.9991 | 0.9971 | 0.9981 |
| 25 | 0.10% | 0.9993 | 0.9972 | 0.9983 |
| 50 | 0.19% | 0.9993 | 0.9975 | 0.9984 |
| 100 | 0.38% | 0.9993 | 0.9977 | 0.9985 |
| 170 | 0.65% | 0.9997 | 0.9977 | 0.9987 |

## Blocking

Recall of the candidate set: **0.9951** (15,421 true pairs, 26,323 candidates, reduction ratio 0.99963).

| pass | pairs | recall alone | precision alone | found only by this pass |
|---|---|---|---|---|
| B1 | 15,837 | 0.7868 | 0.7661 | 15 |
| B2 | 10,174 | 0.6592 | 0.9991 | 3 |
| B3 | 13,608 | 0.6197 | 0.7023 | 133 |
| B4 | 5,171 | 0.2742 | 0.8176 | 9 |
| B5 | 127 | 0.0006 | 0.0709 | 9 |
| B6 | 11,236 | 0.7116 | 0.9767 | 87 |
| B7 | 12,861 | 0.7988 | 0.9579 | 23 |
| B8 | 738 | 0.0473 | 0.9892 | 21 |
| B9 | 0 | 0.0000 | 0.0000 | 0 |
| B10 | 13,241 | 0.8409 | 0.9793 | 34 |
| B11 | 13,198 | 0.6940 | 0.8109 | 100 |

## What the model gets wrong

14 false-positive pairs and 47 false-negative pairs, out of 15,421 true pairs.

### False positives: who gets merged by mistake

* **twin**: 10
* **family**: 3
* **family + same name**: 1

### False negatives: why a true pair was missed

* **not proposed by blocking**: 18
* **scored below threshold**: 16
* **scored above threshold but split by clustering**: 13

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 32 | 68% | 0.74% |
| initial_given | 22 | 47% | 1.23% |
| addr_missing | 17 | 36% | 0.74% |
| dob_missing | 15 | 32% | 2.02% |
| member_missing | 14 | 30% | 0.67% |
| old_address | 12 | 26% | 0.40% |
| nickname | 12 | 26% | 0.57% |
| phone_typo | 10 | 21% | 1.14% |
| given_typo | 9 | 19% | 0.55% |
| maiden_name | 8 | 17% | 2.39% |
| addr_typo | 7 | 15% | 0.46% |
| family_phonetic | 7 | 15% | 1.07% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| PHARM / PHARM | 9 | 4 |
| CLINIC / CLINIC | 11 | 0 |
| CLINIC / PHARM | 6 | 2 |
| CLAIMS / CLINIC | 7 | 0 |
| CLINIC / HOSP | 3 | 3 |
| HOSP / HOSP | 3 | 2 |
| CLAIMS / HOSP | 2 | 2 |
| CLAIMS / PHARM | 3 | 0 |
| CLAIMS / CLAIMS | 2 | 0 |
| HOSP / PHARM | 1 | 1 |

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
