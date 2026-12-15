# Model comparison and ablations (dev partition)

All rows: same blocked candidate pairs, isotonic calibration on `calib`, `t_link` chosen on dev by the best pairwise F1 of plain connected components. Higher F1 / AUC / AP is better; lower log loss / Brier / ECE is better.

| group | variant | F1 | precision | recall | AUC | avg. precision | log loss | ECE |
|---|---|---|---|---|---|---|---|---|
| model | LightGBM (monotone, final) | 0.9970 | 0.9977 | 0.9962 | 0.99994 | 0.99993 | 0.0071 | 0.0007 |
| model | logistic regression | 0.9932 | 0.9898 | 0.9966 | 0.99974 | 0.99967 | 0.0175 | 0.0012 |
| model | sklearn HistGradientBoosting | 0.9972 | 0.9978 | 0.9966 | 0.99992 | 0.99990 | 0.0073 | 0.0007 |
| model | LightGBM without monotone | 0.9969 | 0.9971 | 0.9967 | 0.99990 | 0.99986 | 0.0074 | 0.0007 |
| calibration | LightGBM, raw (uncalibrated) | 0.9970 | 0.9977 | 0.9962 | 0.99996 | 0.99996 | 0.0068 | 0.0005 |
| calibration | LightGBM + isotonic | 0.9970 | 0.9977 | 0.9962 | 0.99994 | 0.99993 | 0.0071 | 0.0007 |
| drop group | without names | 0.9878 | 0.9836 | 0.9919 | 0.99941 | 0.99936 | 0.0265 | 0.0007 |
| drop group | without dob | 0.9964 | 0.9964 | 0.9963 | 0.99993 | 0.99992 | 0.0092 | 0.0007 |
| drop group | without sex | 0.9959 | 0.9971 | 0.9948 | 0.99995 | 0.99994 | 0.0086 | 0.0013 |
| drop group | without phone | 0.9964 | 0.9961 | 0.9966 | 0.99983 | 0.99977 | 0.0087 | 0.0004 |
| drop group | without address | 0.9960 | 0.9954 | 0.9967 | 0.99987 | 0.99985 | 0.0088 | 0.0007 |
| drop group | without member | 0.9967 | 0.9969 | 0.9965 | 0.99985 | 0.99977 | 0.0087 | 0.0009 |
| drop group | without context | 0.9962 | 0.9978 | 0.9947 | 0.99984 | 0.99976 | 0.0085 | 0.0006 |

## Blocking

20,220 records, 25,707 true pairs, 48,347 candidate pairs; recall **0.9939**, reduction ratio 0.99976.

| pass | recall alone | precision alone |
|---|---|---|
| B1 | 0.8510 | 0.6636 |
| B2 | 0.7518 | 0.9948 |
| B3 | 0.7101 | 0.7178 |
| B4 | 0.3070 | 0.7099 |
| B5 | 0.0025 | 0.2344 |
| B6 | 0.7948 | 0.9746 |
| B7 | 0.8614 | 0.9287 |
| B8 | 0.0317 | 0.9611 |

## Clustering

| method | precision | recall | F1 |
|---|---|---|---|
| connected components | 0.9931 | 0.9979 | 0.9955 |
| consistent clustering (components + average linkage) | 0.9990 | 0.9974 | 0.9982 |
