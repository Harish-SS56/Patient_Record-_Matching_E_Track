import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { heat, Kpi } from "./charts";

describe("heat", () => {
  it("runs from a light to a dark blue as the value rises", () => {
    const channel = (v: number) => Number(/rgb\((\d+),/.exec(heat(v).background)![1]);
    expect(channel(0)).toBeGreaterThan(channel(50));
    expect(channel(50)).toBeGreaterThan(channel(100));
  });

  it("flips the text to white on dark cells so it stays readable", () => {
    expect(heat(10).color).toBe("#0f172a");
    expect(heat(90).color).toBe("#fff");
  });

  it("clamps values outside 0 to 100", () => {
    expect(heat(-30)).toEqual(heat(0));
    expect(heat(250)).toEqual(heat(100));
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
