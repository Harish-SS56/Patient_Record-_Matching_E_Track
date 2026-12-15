# Robustness: the same pipeline on noisier data

Pairwise F1 on each dataset's dev partition. *Shipped* is the model built on the main data, unchanged, with its thresholds; *retrained* is a model trained on that dataset's own train and calib partitions. Intervals are 95% block-bootstrap intervals. Datasets come from `data_generation/synth/stress.py` (different seeds, so no overlap with the main data).

| data | records | blocking recall | E0 exact | E1 rules | shipped model | retrained |
|---|---|---|---|---|---|---|
| as built (seed 20261214) | 20,220 | 0.9976 | 0.7328 | 0.9637 | **0.9986** [0.9979, 0.9992] | - |
| noise x1.5 | 11,982 | 0.9951 | 0.6127 | 0.9586 | **0.9980** [0.9971, 0.9990] | 0.9984 [0.9974, 0.9992] |
| noise x2 | 12,091 | 0.9860 | 0.5296 | 0.9386 | **0.9959** [0.9945, 0.9972] | 0.9966 [0.9952, 0.9978] |
| noise x3 | 12,129 | 0.9577 | 0.3855 | 0.8874 | **0.9875** [0.9850, 0.9902] | 0.9880 [0.9851, 0.9907] |
| noise x2 + 3x twins/Jr-Sr/siblings | 12,021 | 0.9857 | 0.5273 | 0.9164 | **0.9924** [0.9895, 0.9945] | 0.9935 [0.9908, 0.9957] |
