import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Reason, RecordView } from "../api/client";
import { Badge, CompareTable, ErrorNote, Reasons, RecordLine } from "./ui";

const rec = (over: Partial<RecordView>): RecordView =>
  ({ record_id: 1, source_system: "HOSP", source_record_key: "H-1", ...over }) as RecordView;

describe("CompareTable", () => {
  const a = rec({ record_id: 11, given_name: "Michael", family_name: "Walker", dob: "1985-06-15", phone: "5551234567", source_system: "HOSP" });
  const b = rec({ record_id: 22, given_name: "Mike", family_name: "Walker", dob: "1985-06-15", phone: null, source_system: "CLINIC" });

  it("highlights a field that differs on both sides and says so in words", () => {
    render(<CompareTable a={a} b={b} />);
    const row = screen.getByText("given name").closest("tr")!;
    expect(row).toHaveClass("bg-amber-50");
    expect(within(row).getByText("differs")).toBeInTheDocument();
  });

  it("does not highlight fields that agree", () => {
    render(<CompareTable a={a} b={b} />);
    expect(screen.getByText("family name").closest("tr")).not.toHaveClass("bg-amber-50");
    expect(screen.getByText("date of birth").closest("tr")).not.toHaveClass("bg-amber-50");
  });

  it("marks a field that is missing on one side rather than calling it a difference", () => {
    render(<CompareTable a={a} b={b} />);
    const row = screen.getByText("phone").closest("tr")!;
    expect(within(row).getByText("one side missing")).toBeInTheDocument();
    expect(row).not.toHaveClass("bg-amber-50");
  });

  it("never flags the source system as a difference, and names the records in the header", () => {
    render(<CompareTable a={a} b={b} />);
    expect(screen.getByText("source").closest("tr")).not.toHaveClass("bg-amber-50");
    expect(screen.getByText("record 11")).toBeInTheDocument();
    expect(screen.getByText("record 22")).toBeInTheDocument();
  });
});

describe("Reasons", () => {
  const reasons: Reason[] = [
    { feature: "dob_exact", effect: 2.4, direction: "match", text: "same date of birth" },
    { feature: "family_dm_eq", effect: -1.1, direction: "no_match", text: "different family name sound" },
    { feature: "phone_eq", effect: 0, direction: "neutral", text: "no phone on one side" },
  ] as Reason[];

  it("labels each reason in words as well as colour, so it reads without colour vision", () => {
    render(<Reasons reasons={reasons} />);
    expect(screen.getByText("supports a match:")).toBeInTheDocument();
    expect(screen.getByText("argues against a match:")).toBeInTheDocument();
    expect(screen.getByText("nothing to compare:")).toBeInTheDocument();
  });

  it("shows the plain-language text of every reason", () => {
    render(<Reasons reasons={reasons} />);
    expect(screen.getByText(/same date of birth/)).toBeInTheDocument();
    expect(screen.getByText(/different family name sound/)).toBeInTheDocument();
  });

  it("renders nothing when there are no reasons", () => {
    const { container } = render(<Reasons reasons={[]} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("Badge, ErrorNote and RecordLine", () => {
  it("uses words for the three decisions", () => {
    render(<><Badge decision="match" /><Badge decision="review" /><Badge decision="no_match" /></>);
    expect(screen.getByText("match")).toBeInTheDocument();
    expect(screen.getByText("needs review")).toBeInTheDocument();
    expect(screen.getByText("no match")).toBeInTheDocument();
  });

  it("announces an error as an alert and renders nothing without one", () => {
    const { rerender, container } = render(<ErrorNote error={new Error("the model is not loaded")} />);
    expect(screen.getByRole("alert")).toHaveTextContent("the model is not loaded");
    rerender(<ErrorNote error={null} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("summarises a record on one line and copes with a record that has no name", () => {
    const { rerender } = render(<RecordLine r={rec({ given_name: "Asha", middle_initial: "K", family_name: "Nair", dob: "1990-02-03", record_id: 7 })} />);
    expect(screen.getByText("Asha K Nair")).toBeInTheDocument();
    expect(screen.getByText(/HOSP #7/)).toBeInTheDocument();
    rerender(<RecordLine r={rec({})} />);
    expect(screen.getByText("(no name)")).toBeInTheDocument();
  });
});
