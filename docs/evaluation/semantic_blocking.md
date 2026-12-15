# Semantic blocking: measured, not adopted

The plan listed embedding retrieval (pgvector) as a stretch: it would run as a second pass and "join the pipeline only if dev recall rises without lowering precision". Measured on the dev partition (20,220 records, 25,707 true pairs) with `BAAI/bge-small-en-v1.5` (33M parameters, CPU, 13.2 s to embed every name; no GPU or hosted model is needed).

The SQL passes already reach recall **0.9976** with candidate precision 0.4995; **61** true pairs are missed. Those are the only pairs a new pass could add.

## Does it rank the missed partner near the top?

Share of the missed pairs whose partner is within the K nearest neighbours of the record, by name.

| K | sentence embedding | string similarity (rapidfuzz WRatio) |
|---|---|---|
| 1 | 4.9% | 14.8% |
| 5 | 21.3% | 55.7% |
| 10 | 23.0% | 70.5% |
| 20 | 34.4% | 78.7% |
| 50 | 39.3% | 90.2% |

Plain string similarity retrieves the missed partner far more often than the embedding does: a name is a short string where spelling carries the signal, and a general-purpose embedding model smooths it away.

## What would a kNN pass cost?

| neighbours | min cosine | new candidate pairs | of which true | precision of the new pairs | recall gain |
|---|---|---|---|---|---|
| 5 | 0.8 | 22,630 | 13 | 0.06% | +0.05% |
| 10 | 0.8 | 39,475 | 14 | 0.03% | +0.05% |
| 10 | 0.85 | 5,996 | 2 | 0.03% | +0.01% |

## Decision

**Not adopted.** The best setting adds 39,475 candidate pairs (the set has 51,347) to recover 14 true ones, a recall gain of 0.05%; nearly all of the new pairs are different people, so candidate precision falls and the scoring model would spend its time rejecting them. That fails the plan's rule. No pgvector extension, migration or embedding dependency was added to the pipeline.

What the 61 missed pairs look like (a pair can count in several rows): 30 where a date of birth is missing on at least one side; 12 where dates of birth are equal; 0 where phone numbers are equal; 27 where postal codes are equal; 26 where names are very similar (WRatio 85 or more).

Reproduce: `pip install fastembed`, load the data (`python -m linkage load`), block the dev partition on its own (`python -m linkage block --partition dev`; a database blocked across all partitions also holds cross-partition pairs, which the script ignores), then run `python backend/experiments/semantic_blocking.py`.
