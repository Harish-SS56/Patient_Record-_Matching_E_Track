import { useMutation } from "@tanstack/react-query";
import { ChevronDown, Eraser, FilePlus2, Search, UserSearch } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, type RecordIn, type Schemas } from "../api/client";
import { useAuth } from "../app/auth";
import { Reasons, RecordLine } from "../components/record";
import { Badge, Button, Card, CardHeader, DecisionBadge, EmptyState, ErrorNote, Field, Input, Notice, PageHeader, Select, toast, Tooltip } from "../ui";

const EMPTY = {
  given_name: "", family_name: "", dob: "", sex: "", phone: "", address_line1: "", city: "", state: "", postal_code: "", member_id: "",
};
type Form = typeof EMPTY;

const PRESETS: { label: string; hint: string; form: Partial<Form> }[] = [
  { label: "Typo and nickname", hint: "Mikey Walkr, born 1981-01-28", form: { given_name: "Mikey", family_name: "Walkr", dob: "1981-01-28", sex: "M" } },
  { label: "Initial only", hint: "M Walker, born 1981-01-28", form: { given_name: "M", family_name: "Walker", dob: "1981-01-28" } },
  { label: "Wrong birth date", hint: "Mike Walker, off by one day", form: { given_name: "Mike", family_name: "Walker", dob: "1981-01-29", sex: "M" } },
  { label: "Nobody we know", hint: "Should find no match", form: { given_name: "Zebulon", family_name: "Quarrington", dob: "1944-03-02", sex: "M" } },
];

/** Blank inputs are sent as missing values, not as empty strings. */
export function toRecord(f: Form): RecordIn {
  const v = (s: string) => (s.trim() === "" ? null : s.trim());
  return {
    given_name: v(f.given_name), family_name: v(f.family_name), dob: v(f.dob), sex: v(f.sex) as RecordIn["sex"],
    phone: v(f.phone), address_line1: v(f.address_line1), city: v(f.city), state: v(f.state),
    postal_code: v(f.postal_code), member_id: v(f.member_id), source_system: "API",
  };
}

const ACTION_TEXT: Record<string, string> = {
  attached: "linked to an existing entity",
  new_entity: "no match found, so a new entity was created",
};

function EntityMatchCard({ m }: { m: Schemas["EntityMatch"] }) {
  return (
    <Card>
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <h3 className="text-base font-semibold text-ink-950">
          {m.entity_id != null ? (
            <Link to={`/app/entities/${m.entity_id}`} className="text-brand-700 underline decoration-brand-300 underline-offset-2 hover:decoration-brand-700">
              Entity {m.entity_id}
            </Link>
          ) : (
            "Unlinked records"
          )}
        </h3>
        <DecisionBadge decision={m.decision} />
        <span className="text-sm tabular-nums text-ink-700">score {m.score.toFixed(3)}</span>
      </div>
      <ul className="divide-y divide-line">
        {m.records.map((r, i) => (
          <li key={r.record.record_id} className="py-3 first:pt-0 last:pb-0">
            <RecordLine r={r.record} />
            <p className="mb-2 mt-0.5 text-xs text-ink-600">
              score {r.score.toFixed(3)} · found by {r.blocking_passes.join(", ")}
            </p>
            {i === 0 && <Reasons reasons={r.reasons} />}
          </li>
        ))}
      </ul>
    </Card>
  );
}

export default function MatchPage() {
  const { canWrite } = useAuth();
  const [form, setForm] = useState<Form>(EMPTY);
  const match = useMutation({ mutationFn: (r: RecordIn) => api.match(r) });
  const add = useMutation({
    mutationFn: (r: RecordIn) => api.addRecord(r),
    onSuccess: (d) => toast.success(`Stored as record ${d.record_id}`, { description: `Entity ${d.entity_id}` }),
  });
  const set = (k: keyof Form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });
  const hasName = form.given_name.trim() !== "" || form.family_name.trim() !== "";
  const run = (f: Form) => {
    add.reset();
    match.mutate(toRecord(f));
  };

  const relevant = match.data?.matches.filter((m) => m.decision !== "no_match") ?? [];
  const rest = match.data?.matches.filter((m) => m.decision === "no_match") ?? [];

  return (
    <>
      <PageHeader
        title="Find a patient"
        description="Describe a record, however incomplete or misspelt. The system ranks the people it may belong to and says why."
      />
      <div className="grid items-start gap-6 lg:grid-cols-[23rem_1fr]">
        <Card className="lg:sticky lg:top-20">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              run(form);
            }}
            className="space-y-4"
          >
            <CardHeader title="Record to look up" className="mb-0" />
            <div className="flex flex-wrap gap-1.5" role="group" aria-label="Examples">
              {PRESETS.map((p) => (
                <Tooltip key={p.label} label={p.hint}>
                  <button
                    type="button"
                    className="rounded-full border border-control bg-white px-3 py-1 text-xs font-medium text-ink-800 transition-colors hover:border-brand-600 hover:bg-brand-50"
                    onClick={() => {
                      const f = { ...EMPTY, ...p.form };
                      setForm(f);
                      run(f);
                    }}
                  >
                    {p.label}
                  </button>
                </Tooltip>
              ))}
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Given name">{(p) => <Input {...p} value={form.given_name} onChange={set("given_name")} autoComplete="off" />}</Field>
              <Field label="Family name">{(p) => <Input {...p} value={form.family_name} onChange={set("family_name")} autoComplete="off" />}</Field>
              <Field label="Date of birth">{(p) => <Input {...p} type="date" value={form.dob} onChange={set("dob")} />}</Field>
              <Field label="Sex">
                {(p) => (
                  <Select {...p} value={form.sex} onChange={set("sex")}>
                    <option value="">Unknown</option>
                    <option value="F">F</option>
                    <option value="M">M</option>
                  </Select>
                )}
              </Field>
              <Field label="Phone" className="col-span-2">{(p) => <Input {...p} type="tel" value={form.phone} onChange={set("phone")} autoComplete="off" />}</Field>
              <Field label="Street address" className="col-span-2">{(p) => <Input {...p} value={form.address_line1} onChange={set("address_line1")} autoComplete="off" />}</Field>
              <Field label="City">{(p) => <Input {...p} value={form.city} onChange={set("city")} autoComplete="off" />}</Field>
              <Field label="State">{(p) => <Input {...p} value={form.state} onChange={set("state")} autoComplete="off" />}</Field>
              <Field label="Postal code">{(p) => <Input {...p} value={form.postal_code} onChange={set("postal_code")} autoComplete="off" />}</Field>
              <Field label="Member number">{(p) => <Input {...p} value={form.member_id} onChange={set("member_id")} autoComplete="off" />}</Field>
            </div>
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <Button type="submit" loading={match.isPending} disabled={!hasName} icon={<Search className="size-4" aria-hidden />}>
                {match.isPending ? "Searching…" : "Find matches"}
              </Button>
              <Tooltip label={canWrite ? "Store this record and link it to an entity" : "Your account can look but not change records (viewer role)."}>
                <span>
                  <Button variant="secondary" loading={add.isPending} disabled={!canWrite || !hasName} onClick={() => add.mutate(toRecord(form))} icon={<FilePlus2 className="size-4" aria-hidden />}>
                    Add as new record
                  </Button>
                </span>
              </Tooltip>
              <Button variant="ghost" size="icon" aria-label="Clear the form" onClick={() => { setForm(EMPTY); match.reset(); add.reset(); }}>
                <Eraser className="size-4" aria-hidden />
              </Button>
            </div>
            {!hasName && <p className="text-xs text-ink-600">Enter at least a given or a family name.</p>}
          </form>
        </Card>

        <div className="space-y-4" aria-live="polite">
          <ErrorNote error={match.error ?? add.error} />
          {add.data && (
            <Notice tone="ok" title={`Stored as record ${add.data.record_id}`}>
              {ACTION_TEXT[add.data.action] ?? "uncertain: a new entity was created and queued for review"} (
              <Link className="font-medium underline" to={`/app/entities/${add.data.entity_id}`}>
                entity {add.data.entity_id}
              </Link>
              {add.data.best_score != null && `, score ${add.data.best_score.toFixed(3)}`}).
            </Notice>
          )}
          {!match.data && !match.isPending && !match.error && (
            <EmptyState icon={UserSearch} title="Nothing searched yet">
              Fill in what you know and press “Find matches”, or try one of the examples above.
            </EmptyState>
          )}
          {match.isPending && <p className="text-sm text-ink-600" role="status">Scoring candidate records…</p>}
          {match.data && (
            <>
              <p className="flex flex-wrap items-center gap-2 text-sm text-ink-700">
                <Badge tone="neutral">{match.data.candidates_scored.toLocaleString("en-US")} candidates scored</Badge>
                <Badge tone="neutral">{match.data.took_ms} ms</Badge>
                <span className="text-ink-600">
                  match at ≥ {String(match.data.thresholds.t_review_high)}, review at ≥ {String(match.data.thresholds.t_review_low)}
                </span>
              </p>
              {match.data.limited_evidence && match.data.note && (
                <Notice tone="warn" title="Limited evidence">
                  {match.data.note}
                </Notice>
              )}
              {relevant.length === 0 && (
                <EmptyState title="No likely match">
                  This looks like a new patient. Use “Add as new record” to store it{canWrite ? "" : " (needs a reviewer account)"}.
                </EmptyState>
              )}
              {relevant.map((m) => (
                <EntityMatchCard key={m.entity_id ?? "none"} m={m} />
              ))}
              {rest.length > 0 && (
                <details className="group rounded-card border border-line bg-white p-4 text-sm shadow-card">
                  <summary className="flex cursor-pointer list-none items-center justify-between font-medium text-ink-800">
                    {rest.length} other candidate{rest.length === 1 ? "" : "s"} below the review threshold (not the same person)
                    <ChevronDown className="size-4 transition-transform group-open:rotate-180" aria-hidden />
                  </summary>
                  <div className="mt-4 space-y-4">
                    {rest.map((m) => (
                      <EntityMatchCard key={m.entity_id ?? "none"} m={m} />
                    ))}
                  </div>
                </details>
              )}
            </>
          )}
        </div>
      </div>
    </>
  );
}
