import { describe, expect, it } from "vitest";
import { contrast, parseColor } from "./contrast";

describe("contrast", () => {
  it("is 21 for black on white and 1 for a colour on itself", () => {
    expect(contrast("#000000", "#ffffff")).toBeCloseTo(21, 5);
    expect(contrast("#336699", "#336699")).toBeCloseTo(1, 5);
  });

  it("does not depend on which colour is the foreground", () => {
    expect(contrast("#0e625c", "#ffffff")).toBe(contrast("#ffffff", "#0e625c"));
  });

  it("matches a known pair: #767676 on white is the classic 4.54:1", () => {
    expect(contrast("#767676", "#ffffff")).toBeCloseTo(4.54, 2);
  });

  it("reads hex, short hex and rgb()", () => {
    expect(parseColor("#fff")).toEqual([255, 255, 255]);
    expect(parseColor("#0e625c")).toEqual([14, 98, 92]);
    expect(parseColor("rgb(1, 2, 3)")).toEqual([1, 2, 3]);
    expect(() => parseColor("teal")).toThrow();
  });
});
