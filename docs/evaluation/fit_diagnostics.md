# Over- and underfitting diagnostics

Shipped model `lgbm-1178755e` (link threshold 0.56). Candidate pairs per partition, all blocked with B1 to B11: train 633,637, calib 78,023, dev 51,347. Only the train, calib and dev partitions are read; the sealed test partition is not. `experiments/fit_diagnostics.py` reproduces every number.

**Read this first.** The shipped model was trained on the candidate pairs that existed before blocking passes B10 and B11 were added (615,476 train pairs; those passes later added about 3,000 dev pairs and 18,000 train pairs). It scores the larger sets in production and in every number below, so train, calib and dev here are all slightly outside what it was fitted on. The learning curve and capacity sweep retrain on the current candidates.

## 1. The shipped model on each partition (pair level)

`train` is what the model was fitted on, `calib` chose the number of trees and fitted the calibration, `dev` chose the two thresholds. All three are disjoint in entities.

| partition | pairs | true pairs | AUC | average precision | log loss | Brier | calibration error | pair F1 at threshold | errors at threshold |
|---|---|---|---|---|---|---|---|---|---|
| train | 633,637 | 143,511 | 0.99999 | 0.99999 | 0.00179 | 0.00046 | 0.00070 | 0.9990 | 289 |
| calib | 78,023 | 35,385 | 0.99998 | 0.99997 | 0.00537 | 0.00147 | 0.00069 | 0.9981 | 135 |
| dev | 51,347 | 25,646 | 0.99994 | 0.99993 | 0.00784 | 0.00206 | 0.00141 | 0.9976 | 122 |

Train minus dev: average precision +0.00006, pair F1 +0.0014, log loss -0.00605.

## 2. Name frequencies: does counting the dev names help the dev score?

The rarity features use name counts taken over every record, so a name that occurs once in the data (a typo) counts once, and a record the model has never seen would count zero. Dev is scored twice: with the shipped counts, and with counts from train and calib only.

| name counts | precision | recall | F1 after clustering | average precision (pairs) |
|---|---|---|---|---|
| counts over all records (shipped) | 0.9989 | 0.9983 | 0.9986 | 0.99993 |
| counts from train + calib only (dev names unseen) | 0.9974 | 0.9979 | 0.9976 | 0.99992 |

With the dev names left out of the counts, F1 after clustering is 0.9976 instead of 0.9986 (-0.0010; precision -0.0016, recall -0.0005). The counts are frozen in the model at training time and cover every record then in the database, so the dev and rehearsal-test partitions were counted in them. A sealed set loaded later is not, which is the second row: read the sealed-set result against that figure, not the first. Fixing it properly means leave-one-out counts in the feature and a retrain; the effect is small enough that it was not done.

## 3. Learning curve: retrain on a fraction of the train pairs

| share of train pairs | pairs | trees | train AP | dev AP | train log loss | dev log loss | dev pair F1 |
|---|---|---|---|---|---|---|---|
| 2% | 12,672 | 552 | 1.00000 | 0.99988 | 0.00049 | 0.00986 | 0.9965 |
| 5% | 31,681 | 457 | 1.00000 | 0.99986 | 0.00056 | 0.00985 | 0.9967 |
| 10% | 63,363 | 476 | 1.00000 | 0.99987 | 0.00049 | 0.00969 | 0.9971 |
| 25% | 158,409 | 490 | 1.00000 | 0.99992 | 0.00061 | 0.00866 | 0.9972 |
| 50% | 316,818 | 385 | 1.00000 | 0.99991 | 0.00105 | 0.00768 | 0.9975 |
| 100% | 633,637 | 471 | 1.00000 | 0.99996 | 0.00107 | 0.00701 | 0.9975 |

Going from 50% to 100% of the train pairs moves dev average precision by +0.00005 and dev pair F1 by 0.0000.

## 4. Capacity sweep: retrain with more and fewer leaves per tree

| leaves | trees | train AP | dev AP | train log loss | dev log loss | dev pair F1 |
|---|---|---|---|---|---|---|
| 3 | 1996 | 0.99988 | 0.99991 | 0.00288 | 0.00746 | 0.9974 |
| 7 | 993 | 0.99997 | 0.99993 | 0.00181 | 0.00720 | 0.9976 |
| 15 | 679 | 1.00000 | 0.99992 | 0.00126 | 0.00694 | 0.9976 |
| 31 (shipped) | 471 | 1.00000 | 0.99996 | 0.00107 | 0.00701 | 0.9975 |
| 63 | 371 | 1.00000 | 0.99991 | 0.00088 | 0.00715 | 0.9975 |
| 127 | 386 | 1.00000 | 0.99991 | 0.00066 | 0.00718 | 0.9976 |

## 5. Threshold flatness (dev, pairwise after consistent clustering)

| link threshold | precision | recall | F1 |
|---|---|---|---|
| 0.3 | 0.9945 | 0.9988 | 0.9966 |
| 0.4 | 0.9969 | 0.9988 | 0.9979 |
| 0.5 | 0.9982 | 0.9986 | 0.9984 |
| 0.56 | 0.9989 | 0.9983 | 0.9986 |
| 0.6 | 0.9990 | 0.9979 | 0.9985 |
| 0.7 | 0.9991 | 0.9978 | 0.9984 |
| 0.8 | 0.9998 | 0.9956 | 0.9977 |
| 0.9 | 0.9998 | 0.9925 | 0.9962 |

Across thresholds 0.3 to 0.9 dev F1 ranges from 0.9962 to 0.9986. The shipped threshold was picked as the best of a finer grid on this same partition, so the dev score is the maximum of a curve; the spread above is the most that choice could have flattered it.
