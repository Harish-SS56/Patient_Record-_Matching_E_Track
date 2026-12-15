import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { Suggestion } from "../api/client";
import { Markdown, SuggestionCard } from "./ai";

const suggestion = (over: Partial<Suggestion> = {}): Suggestion =>
  ({ verdict: "same", confidence: "high", rationale: "Same date of birth and phone; the name is a nickname.", evidence_for: ["same phone"],
     evidence_against: ["different street"], check_next: null, cached: false, llm_model: "claude-opus-5-5", ...over }) as Suggestion;

describe("SuggestionCard", () => {
  it("says it is advice and shows the verdict, confidence and both sides of the evidence", () => {
    render(<SuggestionCard s={suggestion()} />);
    expect(screen.getByText(/Advice only/)).toBeInTheDocument();
    expect(screen.getByText("the same person")).toBeInTheDocument();
    expect(screen.getByText("high confidence")).toBeInTheDocument();
    expect(screen.getByText(/same phone/)).toBeInTheDocument();
    expect(screen.getByText(/different street/)).toBeInTheDocument();
  });

  it("offers to accept a verdict only when there is one to accept, and does nothing until clicked", async () => {
    const onApply = vi.fn();
    const { rerender } = render(<SuggestionCard s={suggestion()} onApply={onApply} />);
    expect(onApply).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: /Accept: the same person/ }));
    expect(onApply).toHaveBeenCalledOnce();
    rerender(<SuggestionCard s={suggestion({ verdict: "unsure" })} onApply={onApply} />);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("tells the reviewer when the opinion was saved earlier", () => {
    render(<SuggestionCard s={suggestion({ cached: true })} />);
    expect(screen.getByText("saved earlier")).toBeInTheDocument();
  });
});

describe("Markdown", () => {
  it("renders paragraphs, lists, bold and inline code", () => {
    render(<Markdown text={"A **bold** claim with `code`.\n\n- first\n- second\n\n1. one\n2. two"} />);
    expect(screen.getByText("bold").tagName).toBe("STRONG");
    expect(screen.getByText("code").tagName).toBe("CODE");
    expect(screen.getAllByRole("list")).toHaveLength(2);
    expect(screen.getAllByRole("listitem")).toHaveLength(4);
  });

  it("shows raw HTML in an answer as text instead of running it", () => {
    const { container } = render(<Markdown text={'Look: <img src=x onerror="alert(1)"> and <script>alert(2)</script>'} />);
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("script")).toBeNull();
    expect(container).toHaveTextContent("<script>alert(2)</script>");
  });
});
