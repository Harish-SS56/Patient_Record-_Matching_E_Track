import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { EVIDENCE, allPairs } from "./evidence";

// the figures on the landing page must be the ones in the evaluation report, to the digits shown
const REPORT = resolve(__dirname, "../../../../docs/evaluation/results_dev.json");

describe.skipIf(!existsSync(REPORT))("landing page figures", () => {
  const report = JSON.parse(readFileSync(REPORT, "utf8"));
  const round = (v: number, places = 4) => Number(v.toFixed(places));

  it("match the evaluation report", () => {
    expect(EVIDENCE.records).toBe(report.records);
    expect(EVIDENCE.candidatePairs).toBe(report.candidate_pairs);
    expect(EVIDENCE.blockingRecall).toBe(round(report.blocking.recall));
    expect(EVIDENCE.f1.exact).toBe(round(report.E0_exact_match.f1));
    expect(EVIDENCE.f1.rules).toBe(round(report.E1_rules.f1));
    expect(EVIDENCE.f1.model).toBe(round(report.E2_model_consistent_clusters.f1));
    expect(EVIDENCE.precision).toBe(round(report.E2_model_consistent_clusters.precision));
    expect(EVIDENCE.recall).toBe(round(report.E2_model_consistent_clusters.recall));
    expect(EVIDENCE.modelInterval[0]).toBe(round(report.ci.E2_model_consistent_clusters.f1[0]));
    expect(EVIDENCE.modelInterval[1]).toBe(round(report.ci.E2_model_consistent_clusters.f1[1]));
  });
});

describe("allPairs", () => {
  it("counts every unordered pair of records", () => {
    expect(allPairs(4)).toBe(6);
    expect(allPairs(20220)).toBe(204_414_090);
  });
});
