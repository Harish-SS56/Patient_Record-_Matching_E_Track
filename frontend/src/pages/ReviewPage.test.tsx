import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api, type ReviewQueue } from "../api/client";
import ReviewPage from "./ReviewPage";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const MOCK_QUEUE: ReviewQueue = {
  total: 2,
  items: [
    {
      record_a: {
        record_id: 1,
        source_system: "HOSP",
        source_record_key: "H-1",
        given_name: "george",
        family_name: "murray",
        dob: "2011-01-12",
        sex: "M",
        entity_id: 10,
      },
      record_b: {
        record_id: 2,
        source_system: "TELEHEALTH",
        source_record_key: "T-2",
        given_name: "gerald",
        family_name: "murray",
        dob: "2011-01-12",
        sex: "M",
        entity_id: 20,
      },
      score: 0.96,
      same_entity: false,
      review_reason: "ambiguous_bridge",
      reasons: [{ feature: "date of birth", effect: 5.5, direction: "match", text: "same date of birth" }],
    },
    {
      record_a: {
        record_id: 3,
        source_system: "CLINIC",
        source_record_key: "C-3",
        given_name: "asha",
        family_name: "rao",
        dob: "1991-03-02",
        sex: "F",
        entity_id: 30,
      },
      record_b: {
        record_id: 4,
        source_system: "PHARM",
        source_record_key: "P-4",
        given_name: "a",
        family_name: "rao",
        dob: "1991-03-02",
        sex: "F",
        entity_id: 40,
      },
      score: 0.61,
      same_entity: false,
      review_reason: null,
      reasons: [{ feature: "given name", effect: -0.9, direction: "no_match", text: "one given name is only an initial" }],
    },
  ],
};

describe("ReviewPage interactions", () => {
  it("filters by source system and submits keyboard verdict with notification", async () => {
    vi.spyOn(api, "queue").mockResolvedValue(MOCK_QUEUE);
    const decideSpy = vi.spyOn(api, "decide").mockResolvedValue({ action: "merged entity 20 into 10" });
    const onNotify = vi.fn();
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });

    render(
      <QueryClientProvider client={qc}>
        <ReviewPage onOpenEntity={() => {}} onNotify={onNotify} />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("ambiguous bridge")).toBeInTheDocument();
    expect(screen.getByText("gerald")).toBeInTheDocument();
    expect(screen.getByText("asha")).toBeInTheDocument();

    // Filter to TELEHEALTH only
    fireEvent.change(screen.getByLabelText("Filter by source system"), { target: { value: "TELEHEALTH" } });
    expect(screen.getByText("gerald")).toBeInTheDocument();
    expect(screen.queryByText("asha")).not.toBeInTheDocument();

    // Keyboard shortcut 's' submits Same person for the focused card
    fireEvent.keyDown(window, { key: "s" });
    await waitFor(() => expect(decideSpy).toHaveBeenCalledTimes(1));
    expect(decideSpy).toHaveBeenCalledWith({
      record_a: 1,
      record_b: 2,
      verdict: "same",
      reviewer: "reviewer",
      note: null,
    });
    expect(onNotify).toHaveBeenCalledWith('Decision "same" saved (merged entity 20 into 10)');
  });
});
