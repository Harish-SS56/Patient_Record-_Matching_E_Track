# Does the language-model copilot help reviewers?

Offline experiment on the **dev** partition. The copilot (`COPILOT_MODEL`, structured verdict, advisory only) judges the 163 pairs the matching model is unsure about (score between 0.306 and 0.9); 84 of them are really the same person. Ground truth is read only to score the answers.

*Blind* variants see just the two records; *informed* variants also see the matching model's score and reasons. "Unsure" answers are abstentions and are left out of accuracy. The language model is never part of the scored predictions: it only advises reviewers.

| who decides | pairs | answered | accuracy when answered (95% CI) | high-confidence answers | accuracy on those |
|---|---|---|---|---|---|
| matching model alone (score >= t_link (0.56)) | 163 | 163 | 63.8% [56.2%, 70.8%] | - | - |
| matching model, best cut-off chosen in hindsight (0.809) | 163 | 163 | 68.1% (optimistic) | - | - |
| Haiku 5.5, blind | 163 | 111 | 66.7% [57.5%, 74.8%] | 31 | 74.2% |
| Haiku 5.5, informed | 163 | 89 | 74.2% [64.2%, 82.1%] | 27 | 74.1% |
| Opus 5.5, blind | 163 | 127 | 87.4% [80.5%, 92.1%] | 22 | 90.9% |
| Opus 5.5, informed | 163 | 94 | 85.1% [76.5%, 90.9%] | 15 | 100.0% |

> **Incomplete:** 39 of 163 requests for *Opus 5.5, informed* failed (HTTP 400 from the API: the account's credit balance ran out during this run). The row covers the pairs that completed. Completed requests are cached, so re-running the command retries only the failed ones.

## What would happen if the verdicts were applied automatically

Not what the product does (a human decides), but it shows how much trust the verdicts deserve. Each verdict becomes a must-link or cannot-link before clustering; pairwise F1 on the dev partition.

| applied | precision | recall | F1 |
|---|---|---|---|
| no review (model only) | 0.9990 | 0.9974 | 0.9982 |
| perfect human reviewer, whole band | 0.9998 | 0.9981 | 0.9989 |
| Haiku blind, every answer | 0.9979 | 0.9963 | 0.9971 |
| Haiku blind, high-confidence answers only | 0.9983 | 0.9972 | 0.9977 |
| Haiku informed, every answer | 0.9983 | 0.9967 | 0.9975 |
| Haiku informed, high-confidence answers only | 0.9984 | 0.9972 | 0.9978 |
| Opus blind, every answer | 0.9988 | 0.9975 | 0.9981 |
| Opus blind, high-confidence answers only | 0.9986 | 0.9975 | 0.9980 |
| Opus informed, every answer | 0.9988 | 0.9974 | 0.9981 |
| Opus informed, high-confidence answers only | 0.9990 | 0.9975 | 0.9982 |

Review cannot fix everything: 25 truly matching pairs score below the band and 28 non-matching pairs score above it, where nobody looks.

Reproduce: `python -m linkage assistant-eval` (needs `ANTHROPIC_API_KEY`; results are cached in the database, so a re-run is free).
