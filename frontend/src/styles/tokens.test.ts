import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { COLORS } from "../components/charts";
import { contrast } from "../lib/contrast";

// The palette is defined once, in index.css. These tests read it from there, so a colour changed for looks cannot quietly make text unreadable.
const css = readFileSync(resolve(__dirname, "../index.css"), "utf8");
const theme = Object.fromEntries([...css.matchAll(/--color-([a-z0-9-]+):\s*(#[0-9a-f]{6});/gi)].map((m) => [m[1], m[2]]));
const c = (name: string) => {
  expect(theme[name], `--color-${name} is defined`).toBeDefined();
  return theme[name];
};
const WHITE = "#ffffff";

describe("palette", () => {
  it("defines every colour as a plain hex value", () => {
    expect(Object.keys(theme).length).toBeGreaterThan(40);
  });

  it("makes body text readable on every surface (WCAG AA, 4.5:1)", () => {
    for (const surface of [WHITE, c("canvas"), c("subtle")]) {
      for (const ink of ["ink-600", "ink-700", "ink-800", "ink-900", "ink-950"]) {
        expect(contrast(c(ink), surface), `${ink} on ${surface}`).toBeGreaterThanOrEqual(4.5);
      }
    }
  });

  it("keeps placeholder text and the brand colour readable on white", () => {
    expect(contrast(c("ink-500"), WHITE)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(c("brand-700"), WHITE)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(c("brand-700"), c("canvas"))).toBeGreaterThanOrEqual(4.5);
  });

  it("puts white text on the brand buttons at 4.5:1 or better, including when pressed", () => {
    for (const shade of ["brand-700", "brand-800", "brand-900"]) expect(contrast(WHITE, c(shade)), shade).toBeGreaterThanOrEqual(4.5);
  });

  it("makes each status colour readable on its own tint, so no status depends on colour perception alone", () => {
    for (const tone of ["ok", "warn", "bad", "info"]) expect(contrast(c(`${tone}-fg`), c(`${tone}-bg`)), tone).toBeGreaterThanOrEqual(4.5);
    expect(contrast(c("neutral-fg"), c("neutral-bg"))).toBeGreaterThanOrEqual(4.5);
    expect(contrast(c("brand-800"), c("brand-100"))).toBeGreaterThanOrEqual(4.5);
  });

  it("draws form-control borders and status marks at 3:1 against white (WCAG non-text contrast)", () => {
    expect(contrast(c("control"), WHITE)).toBeGreaterThanOrEqual(3);
    for (const tone of ["ok", "warn", "bad", "info"]) expect(contrast(c(`${tone}-mid`), WHITE), tone).toBeGreaterThanOrEqual(3);
  });

  it("keeps text on the dark hero and sign-in panel readable", () => {
    for (const ink of ["ink-200", "ink-300"]) expect(contrast(c(ink), c("ink-950")), ink).toBeGreaterThanOrEqual(4.5);
    for (const brand of ["brand-100", "brand-200", "brand-300"]) expect(contrast(c(brand), c("ink-950")), brand).toBeGreaterThanOrEqual(4.5);
    expect(contrast(WHITE, c("ink-950"))).toBeGreaterThanOrEqual(15);
  });

  it("uses chart colours that stand out from white, and the same ones the chart code draws with", () => {
    const series = ["chart-1", "chart-2", "chart-3", "chart-4", "chart-5"];
    for (const s of series) expect(contrast(c(s), WHITE), s).toBeGreaterThanOrEqual(3);
    expect([COLORS.blue, COLORS.orange, COLORS.aqua, COLORS.gold, COLORS.violet]).toEqual(series.map(c));
  });
});
