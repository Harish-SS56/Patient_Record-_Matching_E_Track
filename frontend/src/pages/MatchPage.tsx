import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { api, type RecordIn, type Schemas } from "../api/client";
import { Badge, Card, ErrorNote, Reasons, RecordLine } from "../components/ui";

const EMPTY = {
  given_name: "", family_name: "", dob: "", sex: "", phone: "", address_line1: "", city: "", state: "", postal_code: "", member_id: "",
};
type Form = typeof EMPTY;

const LABELS: Record<keyof Form, string> = {
  given_name: "Given name", family_name: "Family name", dob: "Date of birth", sex: "Sex", phone: "Phone",
  address_line1: "Street address", city: "City", state: "State", postal_code: "Postal code", member_id: "Member number",
};

const PRESETS: { label: string; hint: string; form: Partial<Form> }[] = [
  { label: "Typo and nickname", hint: "Mikey Walkr, born 1981-01-28", form: { given_name: "Mikey", family_name: "Walkr", dob: "1981-01-28", sex: "M" } },
  { label: "Initial only", hint: "M Walker, born 1981-01-28", form: { given_name: "M", family_name: "Walker", dob: "1981-01-28" } },
  { label: "Wrong birth date", hint: "Mike Walker, off by one day", form: { given_name: "Mike", family_name: "Walker", dob: "1981-01-29", sex: "M" } },
  { label: "Nobody we know", hint: "should find no match", form: { given_name: "Zebulon", family_name: "Quarrington", dob: "1944-03-02", sex: "M" } },
];

/** Blank inputs are sent as missing values, not as empty strings. */
function toRecord(f: Form): RecordIn {
  const v = (s: string) => (s.trim() === "" ? null : s.trim());
  return {
    given_name: v(f.given_name), family_name: v(f.family_name), dob: v(f.dob), sex: v(f.sex) as RecordIn["sex"],
    phone: v(f.phone), address_line1: v(f.address_line1), city: v(f.city), state: v(f.state),
    postal_code: v(f.postal_code), member_id: v(f.member_id), source_system: "API",
  };
}

export default function MatchPage({ onOpenEntity }: { onOpenEntity: (id: number) => void }) {
  const [form, setForm] = useState<Form>(EMPTY);
  const match = useMutation({ mutationFn: (r: RecordIn) => api.match(r) });
  const add = useMutation({ mutationFn: (r: RecordIn) => api.addRecord(r) });
  const set = (k: keyof Form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  const relevant = match.data?.matches.filter((m) => m.decision !== "no_match") ?? [];
  const rest = match.data?.matches.filter((m) => m.decision === "no_match") ?? [];
  const entityCard = (m: Schemas["EntityMatch"]) => (
    <Card key={m.entity_id ?? "none"}>
    <div className="mb-2 flex items-center gap-3">
      <h3 className="font-medium">
        {m.entity_id != null ? (
          <button className="text-blue-700 underline" onClick={() => onOpenEntity(m.entity_id!)}>
            Entity {m.entity_id}
          </button>
        ) : (
          "Unlinked records"
        )}
      </h3>
      <Badge decision={m.decision} />
      <span className="text-sm text-slate-600">score {m.score.toFixed(3)}</span>
    </div>
    <ul className="space-y-3">
      {m.records.map((r, i) => (
        <li key={r.record.record_id} className="border-t border-slate-100 pt-2 first:border-0 first:pt-0">
          <RecordLine r={r.record} />
          <p className="mb-1 text-xs text-slate-500">
            score {r.score.toFixed(3)} · found by {r.blocking_passes.join(", ")}
          </p>
          {i === 0 && <Reasons reasons={r.reasons} />}
        </li>
      ))}
    </ul>
    </Card>
  );

  return (
    <div className="grid gap-6 lg:grid-cols-[22rem_1fr]">
      <Card>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            add.reset();
            match.mutate(toRecord(form));
          }}
          className="space-y-3"
        >
          <h2 className="font-medium">Record to look up</h2>
          <div className="flex flex-wrap gap-1.5" aria-label="Examples">
            {PRESETS.map((p) => (
              <button
                key={p.label}
                type="button"
                title={p.hint}
                className="rounded-full border border-slate-300 px-2.5 py-0.5 text-xs text-slate-700 hover:bg-slate-50"
                onClick={() => {
                  setForm({ ...EMPTY, ...p.form });
                  add.reset();
                  match.mutate(toRecord({ ...EMPTY, ...p.form }));
                }}
              >
                {p.label}
              </button>
            ))}
          </div>
          {(Object.keys(EMPTY) as (keyof Form)[]).map((k) => (
            <label key={k} className="block text-sm">
              <span className="text-slate-600">{LABELS[k]}</span>
              {k === "sex" ? (
                <select className="mt-1 w-full rounded border border-slate-300 px-2 py-1" value={form.sex} onChange={set("sex")}>
                  <option value="">unknown</option>
                  <option value="F">F</option>
                  <option value="M">M</option>
                </select>
              ) : (
                <input
                  className="mt-1 w-full rounded border border-slate-300 px-2 py-1"
                  type={k === "dob" ? "date" : "text"}
                  value={form[k]}
                  onChange={set(k)}
                />
              )}
            </label>
          ))}
          <div className="flex gap-2 pt-1">
            <button className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white" disabled={match.isPending}>
              {match.isPending ? "Searching…" : "Find matches"}
            </button>
            <button
              type="button"
              className="rounded border border-slate-300 px-3 py-1.5 text-sm"
              disabled={add.isPending}
              onClick={() => add.mutate(toRecord(form))}
              title="Store this record and link it to an entity"
            >
              Add as new record
            </button>
            <button type="button" className="px-2 text-sm text-slate-500" onClick={() => { setForm(EMPTY); match.reset(); add.reset(); }}>
              clear
            </button>
          </div>
        </form>
      </Card>

      <div className="space-y-4">
        <ErrorNote error={match.error ?? add.error} />
        {add.data && (
          <Card className="border-blue-300 bg-blue-50">
            <p className="text-sm">
              Stored as record <b>{add.data.record_id}</b>:{" "}
              {add.data.action === "attached"
                ? "linked to an existing entity"
                : add.data.action === "new_entity"
                  ? "no match found, new entity created"
                  : "uncertain, new entity created and queued for review"}{" "}
              (
              <button className="text-blue-700 underline" onClick={() => onOpenEntity(add.data.entity_id)}>
                entity {add.data.entity_id}
              </button>
              {add.data.best_score != null && `, score ${add.data.best_score.toFixed(3)}`}).
            </p>
          </Card>
        )}
        {match.data && (
          <>
            <p className="text-sm text-slate-600">
              {match.data.candidates_scored} candidate records scored in {match.data.took_ms} ms · match at ≥{" "}
              {String(match.data.thresholds.t_review_high)}, review at ≥ {String(match.data.thresholds.t_review_low)}
            </p>
            {match.data.limited_evidence && match.data.note && (
              <Card className="border-amber-300 bg-amber-50">
                <p className="text-sm text-amber-900"><b>Limited evidence.</b> {match.data.note}</p>
              </Card>
            )}
            {relevant.length === 0 && (
              <Card>No likely match found: this looks like a new patient. Use “Add as new record” to store it.</Card>
            )}
            {relevant.map((m) => entityCard(m))}
            {rest.length > 0 && (
              <details className="rounded-lg border border-slate-200 bg-white p-3 text-sm">
                <summary className="cursor-pointer text-slate-700">
                  {rest.length} other candidate{rest.length === 1 ? "" : "s"} below the review threshold (not the same person)
                </summary>
                <div className="mt-3 space-y-4">{rest.map((m) => entityCard(m))}</div>
              </details>
            )}
          </>
        )}
      </div>
    </div>
  );
}
