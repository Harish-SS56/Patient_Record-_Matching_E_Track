/**
 * The numbers the landing page shows. They are measured on the held-out development partition of the synthetic dataset and
 * copied from `docs/evaluation/results_dev.json`; `evidence.test.ts` reads that file and fails if any of them drifts.
 */
export const EVIDENCE = {
  records: 20220,
  candidatePairs: 51349,
  blockingRecall: 0.9976,
  /** Pairwise F1, rounded to four places. */
  f1: { exact: 0.7328, rules: 0.9637, model: 0.9986 },
  /** 95% block-bootstrap interval of the shipped model's F1. */
  modelInterval: [0.9979, 0.9992] as const,
  precision: 0.9989,
  recall: 0.9983,
} as const;

/** Pairs a naive comparison of every record with every other would need on the same partition. */
export const allPairs = (records: number) => (records * (records - 1)) / 2;
