import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { contrast } from "../lib/contrast";
import { COLORS, heat, Kpi } from "./charts";

describe("heat", () => {
  const channel = (v: number) => Number(/rgb\((\d+),/.exec(heat(v).background)![1]);

  it("runs from a light to a dark cell as the value rises", () => {
    expect(channel(0)).toBeGreaterThan(channel(50));
    expect(channel(50)).toBeGreaterThan(channel(100));
  });

  it("keeps the text readable on every cell, from 0% to 100%", () => {
    for (let v = 0; v <= 100; v++) {
      const { background, color } = heat(v);
      expect(contrast(color, background), `${v}%`).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("clamps values outside 0 to 100", () => {
    expect(heat(-30)).toEqual(heat(0));
    expect(heat(250)).toEqual(heat(100));
  });
});

describe("chart colours", () => {
  it("stand out from the white card they sit on (3:1 for graphical marks)", () => {
    for (const [name, hex] of Object.entries(COLORS)) {
      expect(contrast(hex, "#ffffff"), name).toBeGreaterThanOrEqual(3);
    }
  });
});

describe("Kpi", () => {
  it("shows the label, the value and an optional note", () => {
    render(<Kpi label="blocking recall" value="99.76%" sub="11 passes" />);
    expect(screen.getByText("blocking recall")).toBeInTheDocument();
    expect(screen.getByText("99.76%")).toBeInTheDocument();
    expect(screen.getByText("11 passes")).toBeInTheDocument();
  });
});
