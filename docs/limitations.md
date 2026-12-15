# Limitations and honest caveats

* **The data is synthetic and its noise is independent per field.** Real registries have correlated errors and systematic
  differences between systems. Our dev F1 of 0.998 is therefore an upper bound for what the same method would score on messy
  production data; the organisers' sealed test set may be harder.
* **Twins and look-alike relatives are the main source of false positives.** Same name, same birth date, same address leaves
  almost nothing to separate them. The system routes such cases to review instead of pretending to know.
* **Records with many missing fields** (no date of birth, no phone, no address) are the main source of false negatives; the
  blocking passes do not reach all of them (blocking recall 99.4%).
* **Calibration is per partition distribution.** Candidate pairs from blocking are about 23% positive in training and 48% in
  calibration, so probabilities are calibrated for the blocked-pair distribution, not for random pairs.
* **Incremental linking is deliberately conservative.** A new record that bridges two existing entities joins one of them and
  queues the other pair; only a reviewer merges entities. Batch re-clustering can therefore differ slightly from incremental
  results.
* **Large components** (more than 25 records) are clustered with the edges that exist rather than all pairwise scores. None
  occurred on dev or test.
* **Not implemented:** the optional LLM reviewer assistant, pgvector embeddings, authentication and authorisation on the API
  (the review UI is meant for a trusted internal network), and background jobs for very large late batches.
* **Privacy.** Records contain personal data fields. Everything here is synthetic. A real deployment needs access control, audit
  of reads, and encryption at rest, which this prototype does not provide.
