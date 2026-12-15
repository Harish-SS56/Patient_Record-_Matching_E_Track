import { describe, expect, it } from "vitest";
import { f4, int, pct, titleCase } from "./format";

describe("format helpers", () => {
  it("shows a dash for a missing number instead of NaN or null", () => {
    expect(pct(null)).toBe("–");
    expect(pct(undefined)).toBe("–");
    expect(f4(null)).toBe("–");
    expect(int(undefined)).toBe("–");
  });

  it("formats proportions as percentages with the requested digits", () => {
    expect(pct(0.9976)).toBe("99.76%");
    expect(pct(0.9576, 1)).toBe("95.8%");
    expect(pct(0)).toBe("0.00%");
  });

  it("keeps four decimals on scores and groups thousands", () => {
    expect(f4(0.99863)).toBe("0.9986");
    expect(int(200000)).toBe("200,000");
  });

  it("turns an identifier into a label", () => {
    expect(titleCase("score_in_review_band")).toBe("Score in review band");
  });
});
