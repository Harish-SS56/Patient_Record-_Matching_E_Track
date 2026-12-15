import { describe, expect, it } from "vitest";
import { parseEntityId } from "./EntityPage";
import { toRecord } from "./MatchPage";
import { keyOf, REASONS } from "./ReviewPage";

describe("toRecord", () => {
  const blank = { given_name: "", family_name: "", dob: "", sex: "", phone: "", address_line1: "", city: "", state: "", postal_code: "", member_id: "" };

  it("sends blank boxes as missing values, not as empty text the matcher would compare", () => {
    const r = toRecord({ ...blank, given_name: " Mikey ", family_name: "Walkr", dob: "1981-01-28" });
    expect(r).toMatchObject({ given_name: "Mikey", family_name: "Walkr", dob: "1981-01-28", sex: null, phone: null, city: null, member_id: null });
  });

  it("marks the record as coming from the API", () => {
    expect(toRecord(blank).source_system).toBe("API");
  });
});

describe("parseEntityId", () => {
  it("accepts whole numbers above zero only", () => {
    expect(parseEntityId("1203")).toBe(1203);
    for (const bad of ["0", "-4", "12.5", "abc", "12abc", "", undefined, "9999999999999999999999"]) expect(parseEntityId(bad)).toBeNull();
  });
});

describe("review", () => {
  it("names the pair by both record numbers", () => {
    expect(keyOf({ record_a: { record_id: 3 }, record_b: { record_id: 9 } } as never)).toBe("3-9");
  });

  it("explains every reason the linker can queue a pair", () => {
    for (const reason of ["ambiguous_bridge", "entity_bridge", "sparse_record", "score_in_review_band"]) {
      expect(REASONS[reason].label).toBeTruthy();
      expect(REASONS[reason].detail.length).toBeGreaterThan(20);
    }
  });
});
