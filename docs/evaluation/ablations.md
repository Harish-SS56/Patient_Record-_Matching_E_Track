# Model comparison and ablations (dev partition)

All rows: same blocked candidate pairs, isotonic calibration on `calib`, `t_link` chosen on dev by the best pairwise F1 of plain connected components. Higher F1 / AUC / AP is better; lower log loss / Brier / ECE is better.

| group | variant | F1 | precision | recall | AUC | avg. precision | log loss | ECE |
|---|---|---|---|---|---|---|---|---|
| model | LightGBM (monotone, final) | 0.9974 | 0.9973 | 0.9975 | 0.99995 | 0.99991 | 0.0070 | 0.0006 |
| model | logistic regression | 0.9934 | 0.9935 | 0.9934 | 0.99976 | 0.99965 | 0.0170 | 0.0010 |
| model | sklearn HistGradientBoosting | 0.9974 | 0.9976 | 0.9972 | 0.99993 | 0.99990 | 0.0067 | 0.0004 |
| model | LightGBM without monotone | 0.9971 | 0.9976 | 0.9966 | 0.99993 | 0.99990 | 0.0067 | 0.0006 |
| calibration | LightGBM, raw (uncalibrated) | 0.9975 | 0.9972 | 0.9978 | 0.99997 | 0.99997 | 0.0065 | 0.0003 |
| calibration | LightGBM + isotonic | 0.9974 | 0.9973 | 0.9975 | 0.99995 | 0.99991 | 0.0070 | 0.0006 |
| drop group | without names | 0.9871 | 0.9814 | 0.9928 | 0.99942 | 0.99928 | 0.0267 | 0.0004 |
| drop group | without dob | 0.9951 | 0.9941 | 0.9961 | 0.99985 | 0.99978 | 0.0122 | 0.0009 |
| drop group | without sex | 0.9964 | 0.9967 | 0.9961 | 0.99995 | 0.99994 | 0.0085 | 0.0009 |
| drop group | without phone | 0.9963 | 0.9945 | 0.9981 | 0.99991 | 0.99988 | 0.0082 | 0.0001 |
| drop group | without address | 0.9969 | 0.9968 | 0.9970 | 0.99996 | 0.99994 | 0.0078 | 0.0005 |
| drop group | without member | 0.9973 | 0.9974 | 0.9973 | 0.99990 | 0.99985 | 0.0078 | 0.0009 |
| drop group | without context | 0.9968 | 0.9967 | 0.9968 | 0.99987 | 0.99978 | 0.0081 | 0.0003 |

## Blocking

20,220 records, 25,707 true pairs, 51,349 candidate pairs; recall **0.9976**, reduction ratio 0.99975.

| pass | recall alone | precision alone |
|---|---|---|
| B1 | 0.8510 | 0.6636 |
| B2 | 0.7536 | 0.9948 |
| B3 | 0.7101 | 0.7178 |
| B4 | 0.3070 | 0.7099 |
| B5 | 0.0005 | 0.0783 |
| B6 | 0.7967 | 0.9745 |
| B7 | 0.8614 | 0.9287 |
| B8 | 0.0317 | 0.9611 |
| B9 | 0.0000 | 0.0000 |
| B10 | 0.8908 | 0.9691 |
| B11 | 0.6771 | 0.8046 |

## Clustering

| method | precision | recall | F1 |
|---|---|---|---|
| connected components | 0.9909 | 0.9988 | 0.9948 |
| consistent clustering (components + average linkage) | 0.9989 | 0.9983 | 0.9986 |
