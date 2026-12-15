import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Reason, RecordView } from "../api/client";
import { Badge, CompareTable, EmptyState, Reasons } from "./ui";

afterEach(cleanup);

const baseRecord: RecordView = {
  record_id: 101,
  source_system: "HOSP",
  source_record_key: "HOSP-000101",
  given_name: "jennifer",
  family_name: "lynch",
  middle_initial: "A",
  dob: "1996-10-08",
  sex: "F",
  phone: "9795664614",
  street: "7847 michael",
  city: "patrickside",
  state: "as",
  postal: "95915",
  entity_id: 14,
};

describe("CompareTable", () => {
  it("highlights differing fields and marks missing fields", () => {
    const other: RecordView = {
      ...baseRecord,
      record_id: 202,
      source_system: "PHARM",
      source_record_key: "PHARM-000202",
      given_name: "jen",
      phone: null,
    };

    render(<CompareTable a={baseRecord} b={other} />);

    const givenRow = screen.getByText("given name").closest("tr")!;
    expect(givenRow).toHaveClass("bg-amber-50/90");
    expect(within(givenRow).getByText("differs")).toBeInTheDocument();

    const phoneRow = screen.getByText("phone").closest("tr")!;
    expect(phoneRow).not.toHaveClass("bg-amber-50/90");
    expect(within(phoneRow).getByText("one side missing")).toBeInTheDocument();

    const dobRow = screen.getByText("date of birth").closest("tr")!;
    expect(within(dobRow).queryByText("differs")).not.toBeInTheDocument();
    expect(within(dobRow).queryByText("one side missing")).not.toBeInTheDocument();

    // Differing source systems are informational, not highlighted as a mismatch
    const sourceRow = screen.getByText("source").closest("tr")!;
    expect(within(sourceRow).queryByText("differs")).not.toBeInTheDocument();
  });
});

describe("Reasons", () => {
  it("labels match, no_match, and neutral directions accessibly", () => {
    const reasons: Reason[] = [
      { feature: "given name", effect: 3.93, direction: "match", text: "given names are nickname or spelling variants" },
      { feature: "phone", effect: -1.42, direction: "no_match", text: "different phone numbers" },
      { feature: "address", effect: 0.0, direction: "neutral", text: "an address is missing" },
    ];

    render(<Reasons reasons={reasons} />);

    expect(screen.getByText("supports a match:")).toBeInTheDocument();
    expect(screen.getByText("+ given names are nickname or spelling variants")).toBeInTheDocument();
    expect(screen.getByText("+3.93")).toBeInTheDocument();

    expect(screen.getByText("argues against a match:")).toBeInTheDocument();
    expect(screen.getByText("− different phone numbers")).toBeInTheDocument();
    expect(screen.getByText("-1.42")).toBeInTheDocument();

    expect(screen.getByText("nothing to compare:")).toBeInTheDocument();
    expect(screen.getByText("· an address is missing")).toBeInTheDocument();
  });

  it("renders nothing when reasons list is empty", () => {
    const { container } = render(<Reasons reasons={[]} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("Badge & EmptyState", () => {
  it("renders decision badge and triggers empty state action", () => {
    const onAction = vi.fn();
    render(
      <div>
        <Badge decision="review" />
        <EmptyState
          title="No matches"
          description="Try another query"
          action={<button onClick={onAction}>Reset</button>}
        />
      </div>,
    );
    expect(screen.getByText("needs review")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Reset" }));
    expect(onAction).toHaveBeenCalledTimes(1);
  });
});
