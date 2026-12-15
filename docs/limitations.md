# Limitations and honest caveats

* **The data is synthetic and its noise is independent per field.** Real registries have correlated errors and systematic
  differences between systems. Our dev F1 of 0.9986 is therefore an upper bound for what the same method would score on messy
  production data; a test set from another source, or real data, may be harder.
* **Twins and look-alike relatives are the main source of false positives.** Same name, same birth date, same address leaves
  almost nothing to separate them. The system routes such cases to review instead of pretending to know.
* **Records with many missing fields** (no date of birth, no phone, no address) are the main source of false negatives; the
  blocking passes do not reach all of them (blocking recall 99.8%).
* **A record with only a name is never called a confident match (fixed, with a measured boundary).** `POST /v1/match` with just
  "John Smith" and a sex used to return a `match` (score 0.917): the swapped-name feature adds a large positive effect and every
  other field is missing, so nothing contradicts it (`api/examples.md`, example 8). A probe with no date of birth, phone, member
  number, health id or street address is now capped at `review`, the response says `limited_evidence`, and the incremental
  linker keeps such a record as its own entity and queues the best candidate (`review_reason: sparse_record`) instead of
  attaching it. The same weakness exists one level down and was measured but not capped: a stored record with no strong field
  can still be matched by a probe that has them. On dev this affects 79 of 25,469 confident pairs and 77 of them are correct
  (97.5%), so capping them in batch would add review work for little gain.
* **The dev score is slightly optimistic, and the sealed score should be read against 0.9976.** The name-frequency features
  (`given_logfreq`, `family_logfreq`) come from counts over all 200,000 records, including the dev and test partitions, so a name
  seen only there is rarer in the model's eyes than a fresh one would be. Counting from the training and calibration partitions
  only moves dev F1 from 0.9986 to 0.9976 (precision -0.0016, recall -0.0005; `evaluation/fit_diagnostics.md`). Fixing it needs
  leave-one-out counts and a retrain, which was not done. There is no sign of overfitting otherwise: train and dev average precision
  are 0.99999 and 0.99993, the learning curve is flat from a quarter of the training pairs, and more tree leaves do not help.
* **The shipped model predates blocking passes B10 and B11.** It was trained on 615,476 training pairs from passes B1 to B9; the
  current blocking yields 633,637. Scores are applied to the later pairs unchanged and the dev result above includes them, but a
  retrain would see them.
* **The normaliser drops some bad values rather than repairing them** (`evaluation/preprocessing_audit.md`): a date of birth of
  `1900-01-01` (the pharmacy system's default, 1,266 records) or after the record's own date (66), the phone `000-000-0000` (1,164
  clinic records), and nine-digit phones with a lost digit (about 1,609). Four-digit postal codes (a lost digit, about 0.2% of each source) are dropped too.
* **Calibration is per partition distribution.** Candidate pairs from blocking are about 23% positive in training and 48% in
  calibration, so probabilities are calibrated for the blocked-pair distribution, not for random pairs.
* **Incremental linking is deliberately conservative.** A new record that bridges two existing entities joins one of them and
  queues the other pair; only a reviewer merges entities. Batch re-clustering can therefore differ slightly from incremental
  results.
* **Large components** (more than 25 records) are clustered with the edges that exist rather than all pairwise scores. None
  occurred on dev or test.
* **Sign-in exists and is off by default.** `AUTH_REQUIRED=true` gives accounts with roles (viewer, reviewer, admin), scrypt
  hashes, short-lived tokens and lockout, and decisions are attributed to the signed-in user (`security.md`). Left unset, the API is
  open. There is no password-reset flow, no multi-factor authentication and no audit of reads; accounts are created on the
  command line, and the per-address sign-in limit trusts the first `X-Forwarded-For` value, so it only holds behind a proxy that sets it. `admin` currently has the same permissions as `reviewer`.
* **Not implemented:** vector embeddings (measured and not adopted, see below), background jobs for very large late batches, and
  a web UI for onboarding a source or for managing accounts (both are command-line steps, `onboarding.md`, `runbook.md`).
* **Semantic blocking and embedding search were tried and left out.** Name embeddings as a twelfth blocking pass added 22,630
  candidate pairs for 13 more true pairs on dev (recall 0.9976 to 0.9978), and an embedding index found the right documentation
  section no more often than the lexical one (`evaluation/semantic_blocking.md`, `evaluation/rag_retrieval.md`). The numbers are on
  synthetic names and 43 hand-written questions, so they say "no evidence of a gain here", not "never useful".
* **Blocking recall is still the first thing to fail under noise.** On generated data with three times the field noise the
  model's pairwise F1 falls from 0.9986 to 0.9875 and blocking recall from 99.8% to 95.8%; the rule baseline falls from 0.964
  to 0.887 and exact match from 0.733 to 0.386 (`evaluation/robustness.md`). Retraining on the noisier data changes the score
  by less than 0.001, so the weakness is candidate generation, not the classifier. Two passes added for this (B10 and B11)
  raised that recall from 93.2% and the F1 from 0.984. The 4% of true pairs still missed mostly have a wrong birth date and
  a different or missing address together, with only an approximately right name; every further rule measured (street, city,
  partial dates) adds about twenty candidate pairs per true pair found (`evaluation/blocking_passes.md`), so they were not added.
* **The AI copilot is advisory, and its measurement is partly incomplete.** On the 163 uncertain dev pairs it is right 87%
  (95% interval 81 to 92%) of the time it answers, against 64% for the matching score, but it abstains on about a quarter of
  the pairs and applying its verdicts automatically does not raise F1. The experiment is on one partition of synthetic
  data; the "informed" Opus row stopped when the API credit ran out (39 of 163 pairs missing, flagged in the report) and
  has to be re-run to complete.
* **The AI layer depends on an external service.** It needs a key, a network and credit, costs about 1.7 US cents per Opus
  call, is rate limited (30 calls a minute for all clients) and its answers can be wrong or incomplete: the UI shows them
  next to the model's own reasons and a human decides. Without a key every other feature works. The chat agent's SQL tool is
  guarded in code and, if `READONLY_DATABASE_URL` is set (`backend/db/readonly_role.sql`), run as a role that cannot write; it is
  off by default, so a deployment has to set it.
* **Onboarding demo is not independent evidence.** The `LAB` demo rows are derived from stored development records
  (attach precision 0.997, recall 1.000 on 400 rows), so it proves the path works, not how accurate it is on a real fifth
  source. A proposed mapping must be reviewed; ambiguous day/month dates and unclear member-number masking are flagged
  rather than guessed.
* **Review queue ties.** The isotonic calibration is a step function, so many queued pairs share one score (for example 0.488)
  and their order within a tie is arbitrary.
* **Privacy.** Records contain personal data fields. Everything here is synthetic, and so is everything the AI layer sends to
  the external API. A real deployment needs access control, audit of reads and encryption at rest, which this prototype does
  not provide, and must either de-identify what is sent to a language-model API or run under an agreement that allows it (for
  example a business associate agreement for health data). This holds for both providers (Anthropic and Groq).
* **The AI layer was measured with one provider, and the fallbacks are unverified.** The copilot's accuracy and the choice of
  default model come from experiments with Claude. The Groq path (`openai/gpt-oss-120b`) is tested for correct plumbing and was
  exercised live on a few pairs and questions, but its accuracy has not been measured, and the free tier (100 requests a day,
  8,000 tokens a minute on the key used here) is too small for the 163-pair experiment in one day or for heavy chat use. The NVIDIA
  and Hugging Face providers are implemented and tested against scripted servers only: no key for either was available, so
  `python -m linkage llm-check` has not been run against them, and their default models are starting points. When this was written
  the Groq daily limit was used up and the Anthropic account had no credit, so the AI layer was off until a key with quota is added.
