# Robustness: the same pipeline on noisier data

Pairwise F1 on each dataset's dev partition. *Shipped* is the model built on the main data, unchanged, with its thresholds; *retrained* is a model trained on that dataset's own train and calib partitions. Intervals are 95% block-bootstrap intervals. Datasets come from `data_generation/synth/stress.py` (different seeds, so no overlap with the main data).

| data | records | blocking recall | E0 exact | E1 rules | shipped model | retrained |
|---|---|---|---|---|---|---|
| as built (seed 20261214) | 20,220 | 0.9939 | 0.7328 | 0.9637 | **0.9982** [0.9975, 0.9989] | - |
| noise x1.5 | 11,982 | 0.9865 | 0.6127 | 0.9582 | **0.9967** [0.9954, 0.9980] | 0.9966 [0.9952, 0.9978] |
| noise x2 | 12,091 | 0.9737 | 0.5296 | 0.9376 | **0.9946** [0.9930, 0.9961] | 0.9943 [0.9920, 0.9959] |
| noise x3 | 12,129 | 0.9321 | 0.3855 | 0.8861 | **0.9837** [0.9808, 0.9867] | 0.9838 [0.9804, 0.9872] |
| noise x2 + 3x twins/Jr-Sr/siblings | 12,021 | 0.9689 | 0.5273 | 0.9167 | **0.9900** [0.9869, 0.9925] | 0.9908 [0.9882, 0.9936] |
