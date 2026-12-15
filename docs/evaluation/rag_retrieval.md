# Documentation search (RAG): does adding embeddings help?

The assistant answers questions about the project by searching its own documentation (256 sections). This compares the full-text search it used before with sentence embeddings (`BAAI/bge-small-en-v1.5`, a 33M-parameter model that runs on the CPU, no external service) and with a fusion of the two. A question counts as answered at K when one of the top K sections (at most two per file) comes from a file that contains the answer. The questions and the accepted files are in `backend/experiments/rag_retrieval.py`; the labels are the team's judgement, so differences of a question or two are noise.

**Set A** (28 questions) was used while trying the fusions. **Set B** (15 questions) was written after the fusion weights were fixed and changed nothing.

## Set A

| retriever | hit@1 | hit@3 | hit@5 |
|---|---|---|---|
| **lexical, full-text only (shipped)** | 54% | 82% | 89% |
| semantic only | 68% | 93% | 96% |
| hybrid, semantic 2 : lexical 1 | 54% | 86% | 93% |
| hybrid, equal weights | 61% | 79% | 93% |

## Set B (held out)

| retriever | hit@1 | hit@3 | hit@5 |
|---|---|---|---|
| **lexical, full-text only (shipped)** | 60% | 93% | 93% |
| semantic only | 67% | 87% | 87% |
| hybrid, semantic 2 : lexical 1 | 73% | 87% | 87% |
| hybrid, equal weights | 80% | 87% | 93% |

## Both sets together (43 questions; questions answered)

| retriever | hit@1 | hit@3 | hit@5 |
|---|---|---|---|
| **lexical, full-text only (shipped)** | 24 | 37 | 39 |
| semantic only | 29 | 39 | 40 |
| hybrid, semantic 2 : lexical 1 | 26 | 37 | 39 |
| hybrid, equal weights | 29 | 35 | 40 |

## Decision

The best alternative at hit@3 is “semantic”, +2 question(s) out of 43 against the full-text search (+5%). One question is 2% of the set, so a difference this size is not evidence of a better retriever. The shipped search stays full-text only: it needs nothing but PostgreSQL and is deterministic, and the measured gain does not pay for an embedding dependency, a migration and a model download. Semantic search did answer some questions the full-text search misses (listed below), so it is the first thing to revisit if the documentation grows. The per-file limit (two sections from one file) is the part that did help; it is in the shipped search.

Questions the shipped search does not answer in its top 3: “How good is the probability calibration?” (rank 4; semantic 1); “How was the synthetic data generated?” (rank none; semantic 1); “How long does an online match request take?” (rank none; semantic 1); “Why is the table not partitioned?” (rank 5; semantic 1); “How are twins and look-alike patients handled?” (rank none; semantic none); “How do I retrain the model on new data?” (rank none; semantic 1).
