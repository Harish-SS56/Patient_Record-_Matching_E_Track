# Evaluation and error analysis: dev partition

Model `lgbm-237c3602`; thresholds {'t_link': 0.42, 't_merge': 0.42, 't_review_low': 0.122, 't_review_high': 0.9, 'dev_f1': 0.9984113088869435}. 11,982 records, 26,323 candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).

## Headline

| method | precision | recall | F1 |
|---|---|---|---|
| E0 exact match on given name + family name + date of birth | 1.0000 | 0.4417 | **0.6127** |
| E1 hand-weighted similarity rules | 0.9659 | 0.9514 | **0.9586** |
| Model, connected components | 0.9870 | 0.9986 | **0.9927** |
| Model + consistent clustering (shipped) | 0.9984 | 0.9984 | **0.9984** |

95% bootstrap intervals for F1 (resampling blocks of records that share a predicted cluster or a true entity, so the dependence inside a cluster is respected):

* E0: 0.6127 [0.5995, 0.6265]
* E1: 0.9586 [0.9524, 0.9647]
* model, components: 0.9927 [0.9877, 0.9965]
* model + consistent clustering: 0.9984 [0.9974, 0.9992]

## What human review buys

179 candidate pairs fall inside the review band [0.122, 0.9]. With a correct reviewer who resolves the most uncertain pairs first, pairwise F1 becomes:

| reviews | share of candidate pairs | precision | recall | F1 |
|---|---|---|---|---|
| 0 | 0.00% | 0.9984 | 0.9984 | 0.9984 |
| 10 | 0.04% | 0.9993 | 0.9986 | 0.9989 |
| 25 | 0.10% | 0.9997 | 0.9986 | 0.9991 |
| 50 | 0.19% | 0.9997 | 0.9988 | 0.9992 |
| 100 | 0.38% | 0.9997 | 0.9988 | 0.9992 |
| 179 | 0.68% | 0.9999 | 0.9990 | 0.9994 |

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

25 false-positive pairs and 24 false-negative pairs, out of 15,421 true pairs.

### False positives: who gets merged by mistake

* **twin**: 23
* **family**: 2

### False negatives: why a true pair was missed

* **not proposed by blocking**: 16
* **scored below threshold**: 7
* **scored above threshold but split by clustering**: 1

### Which kinds of noise sit behind the misses

`miss rate` is the share of true pairs carrying that noise tag that were missed.

| noise tag | missed pairs | share of all misses | miss rate when present |
|---|---|---|---|
| phone_missing | 18 | 75% | 0.42% |
| initial_given | 15 | 62% | 0.84% |
| old_address | 12 | 50% | 0.40% |
| dob_missing | 10 | 42% | 1.34% |
| nickname | 6 | 25% | 0.28% |
| placeholder | 6 | 25% | 1.04% |
| addr_typo | 5 | 21% | 0.33% |
| member_missing | 5 | 21% | 0.24% |
| family_phonetic | 5 | 21% | 0.77% |
| dob_year | 4 | 17% | 0.76% |
| maiden_name | 4 | 17% | 1.19% |
| phone_typo | 4 | 17% | 0.46% |

### By source pair

| source pair | missed pairs | wrongly merged pairs |
|---|---|---|
| CLINIC / HOSP | 1 | 10 |
| PHARM / PHARM | 6 | 5 |
| CLINIC / CLINIC | 7 | 0 |
| HOSP / HOSP | 3 | 2 |
| CLINIC / PHARM | 3 | 1 |
| HOSP / PHARM | 1 | 3 |
| CLAIMS / HOSP | 0 | 3 |
| CLAIMS / CLAIMS | 2 | 0 |
| CLAIMS / CLINIC | 1 | 0 |
| CLAIMS / PHARM | 0 | 1 |

### Most confident false positives

* score 0.998, noise: member_missing, old_address, placeholder, swapped_names
  * A: agarwal harini; 2010-08-30; F; 9099804582
  * B: agarwal harita; 2010-08-30; F; 9099804582; h no 134 50 chand ganj, aligarh
* score 0.998, noise: dob_day, initial_given, swapped_names
  * A: r herrera; 1968-04-15; M; 6737528542; 710 john heights, east chrisfort
  * B: herrera randy; 1968-04-16; M; 6737528542; 710 john heights, east chrisfort
* score 0.938, noise: addr_missing, dob_day, initial_given, member_missing
  * A: r herrera; 1968-04-15; M; 6737528542; 710 john heights, east chrisfort
  * B: randy herrera; 1968-04-16; M; 6737528542
* score 0.938, noise: addr_missing, member_missing, old_address
  * A: heather hanson; 2012-11-10; F; 5752030706
  * B: leah hanson; 2012-11-10; F; 5752030706; 814 johnson extension, vanessaborough
* score 0.917, noise: family_phonetic, old_address, placeholder, swapped_names
  * A: agarwal harini; 2010-08-30; F; 9099804582
  * B: harita agarval; 2010-08-30; F; 9099804582; h no 134 50 chand ganj, aligarh
* score 0.917, noise: addr_typo, dob_missing, given_typo, phone_missing, swapped_names
  * A: omsha som; 2025-05-29; F; 7229067149; h no 127 23 chakarborty, kottayam
  * B: som eessha; F; h no 127 23 chakraborty, kottayam

### Highest-scoring false negatives

* score 0.574, noise: initial_given, nickname, old_address, phone_missing
  * A: m obrien; 1968-07-20; F; 3108280544; 4466 cole port, lake michellemouth
  * B: shelly obrien; 1968-07-20; F; 4466 cole port, lake michellemouth
* score 0.400, noise: family_typo, member_typo, nickname, old_address, phone_missing, phone_typo
  * A: jonny jordn; 2019-10-31; M; 3835598606; 3506 rebecca summit, south davidport
  * B: jonathan jordan; 2019-10-31; M; 7668 monica lodge, north paul
* score 0.381, noise: member_missing, nickname
  * A: mich sanchez; 1999-10-05; F; 3217507129; 1466 rivera expressway, gregorybury
  * B: shelly sanchez; 1999-10-05; F; 3217507129; 1466 rivera expressway, gregorybury
* score 0.267, noise: addr_typo, given_typo, phone_missing
  * A: aji dar; 2005-07-14; M; 142 tellla, proddatur
  * B: jai dar; 2005-07-14; M; 6618456941; 142 tella, proddatur
* score 0.250, noise: addr_typo, nickname, phone_missing
  * A: shelly sanchez; 1999-10-05; F; 3217507129; 1466 rivera expressway, gregorybury
  * B: mich sanchez; 1999-10-05; F; 1466 rivrra expressway, gregorybury
* score 0.250, noise: family_phonetic, maiden_name, old_address, phone_missing, short_form
  * A: baghyawati khatri; 1981-04-10; F
  * B: bagh atval; 1981-04-10; F; 7993271550
