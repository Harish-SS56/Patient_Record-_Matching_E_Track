import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, type RecordIn, type Schemas } from "../api/client";
import { Badge, Card, EmptyState, ErrorNote, Reasons, RecordLine, ScoreBar } from "../components/ui";

const STORAGE_KEY = "linkage:last_match_form";

const EMPTY = {
  given_name: "",
  family_name: "",
  dob: "",
  sex: "",
  phone: "",
  address_line1: "",
  city: "",
  state: "",
  postal_code: "",
  member_id: "",
  external_health_id: "",
};
type Form = typeof EMPTY;

const GROUPS: { title: string; fields: { key: keyof Form; label: string; placeholder?: string }[] }[] = [
  {
    title: "Demographics",
    fields: [
      { key: "given_name", label: "Given name", placeholder: "e.g. Jennifer" },
      { key: "family_name", label: "Family name", placeholder: "e.g. Lynch" },
      { key: "dob", label: "Date of birth" },
      { key: "sex", label: "Sex" },
    ],
  },
  {
    title: "Contact & Address",
    fields: [
      { key: "phone", label: "Phone", placeholder: "(979) 566-4614" },
      { key: "address_line1", label: "Street address", placeholder: "249 Fox Passage" },
      { key: "city", label: "City", placeholder: "Stewartton" },
      { key: "state", label: "State", placeholder: "MN" },
      { key: "postal_code", label: "Postal code", placeholder: "560001" },
    ],
  },
  {
    title: "Health Identifiers",
    fields: [
      { key: "member_id", label: "Member number", placeholder: "MCD53497" },
      { key: "external_health_id", label: "ABHA / External ID", placeholder: "91-1234-5678-9012" },
    ],
  },
];

const PRESETS: { label: string; tag: string; values: Partial<Form> }[] = [
  {
    label: "Jen Lynch",
    tag: "Nickname",
    values: { given_name: "Jen", family_name: "Lynch", dob: "1996-10-08", sex: "F", phone: "(979) 566-4614" },
  },
  {
    label: "Lynch Jennifer",
    tag: "Swapped",
    values: { given_name: "Lynch", family_name: "Jennifer", dob: "1996-10-08", sex: "F", phone: "9795664614" },
  },
  {
    label: "Wahaab Contractr",
    tag: "Typo + IN",
    values: {
      given_name: "Wahaab",
      family_name: "Contractr",
      dob: "1958-05-05",
      sex: "M",
      address_line1: "H No 234 68 Bhasin Path",
      city: "Morena",
      postal_code: "702126",
    },
  },
  {
    label: "G Murray",
    tag: "Twin tie",
    values: {
      given_name: "G",
      family_name: "Murray",
      dob: "2011-01-12",
      sex: "M",
      address_line1: "7222 Scott Court",
      city: "Lake Travis",
      postal_code: "68753",
    },
  },
];

function loadSavedForm(): Form {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return EMPTY;
    return { ...EMPTY, ...(JSON.parse(raw) as Partial<Form>) };
  } catch {
    return EMPTY;
  }
}

/** Blank inputs are sent as missing values, not as empty strings. */
function toRecord(f: Form): RecordIn {
  const v = (s: string) => (s.trim() === "" ? null : s.trim());
  return {
    given_name: v(f.given_name),
    family_name: v(f.family_name),
    dob: v(f.dob),
    sex: v(f.sex) as RecordIn["sex"],
    phone: v(f.phone),
    address_line1: v(f.address_line1),
    city: v(f.city),
    state: v(f.state),
    postal_code: v(f.postal_code),
    member_id: v(f.member_id),
    external_health_id: v(f.external_health_id),
    source_system: "API",
  };
}

function initialsOf(m: Schemas["EntityMatch"]): string {
  const r = m.records[0]?.record;
  if (!r) return "?";
  const a = r.given_name?.[0] ?? "";
  const b = r.family_name?.[0] ?? "";
  return (a + b).toUpperCase() || "P";
}

export default function MatchPage({
  onOpenEntity,
  onNotify,
}: {
  onOpenEntity: (id: number) => void;
  onNotify?: (msg: string) => void;
}) {
  const qc = useQueryClient();
  const [form, setForm] = useState<Form>(loadSavedForm);

  useEffect(() => {
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(form));
    } catch {
      /* ignore */
    }
  }, [form]);

  const match = useMutation({ mutationFn: (r: RecordIn) => api.match(r) });
  const add = useMutation({
    mutationFn: (r: RecordIn) => api.addRecord(r),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ["queue"] });
      qc.invalidateQueries({ queryKey: ["queue-count"] });
      onNotify?.(`Stored record #${res.record_id} → entity ${res.entity_id} (${res.action})`);
    },
  });
  const set = (k: keyof Form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  const relevant = match.data?.matches.filter((m) => m.decision !== "no_match") ?? [];
  const rest = match.data?.matches.filter((m) => m.decision === "no_match") ?? [];

  const entityCard = (m: Schemas["EntityMatch"]) => {
    const lead = m.records[0]?.record;
    const displayName = lead
      ? [lead.given_name, lead.middle_initial, lead.family_name].filter(Boolean).join(" ")
      : "Unlinked candidate";
    return (
      <Card key={m.entity_id ?? `rec-${lead?.record_id ?? "none"}`} className="transition hover:border-slate-300">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-sky-100 text-xs font-bold text-sky-900 ring-1 ring-sky-200">
              {initialsOf(m)}
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-base font-bold text-slate-900 capitalize">{displayName}</h3>
                <Badge decision={m.decision} />
              </div>
              <p className="text-xs text-slate-500">
                {m.entity_id != null ? (
                  <button className="font-semibold text-sky-700 hover:underline" onClick={() => onOpenEntity(m.entity_id!)}>
                    Open Entity #{m.entity_id} →
                  </button>
                ) : (
                  "Unlinked source record"
                )}
                {" · "}
                {m.records.length} linked record{m.records.length === 1 ? "" : "s"} shown
              </p>
            </div>
          </div>
          <ScoreBar score={m.score} />
        </div>

        <ul className="space-y-3">
          {m.records.map((r, i) => (
            <li key={r.record.record_id} className="border-t border-slate-100 pt-3 first:border-0 first:pt-0">
              <RecordLine r={r.record} />
              <div className="mt-1.5 mb-2 flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
                <span className="font-mono">score {r.score.toFixed(3)}</span>
                <span>·</span>
                <span>passes:</span>
                {r.blocking_passes.map((bp) => (
                  <span key={bp} className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] font-medium text-slate-700">
                    {bp}
                  </span>
                ))}
              </div>
              {i === 0 && <Reasons reasons={r.reasons} />}
            </li>
          ))}
        </ul>
      </Card>
    );
  };

  return (
    <div className="grid gap-6 lg:grid-cols-[24rem_1fr]">
      {/* Clinical Intake & Search Panel */}
      <Card className="h-fit">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            add.reset();
            match.mutate(toRecord(form));
          }}
          className="space-y-4"
        >
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-base font-bold text-slate-900">Patient Intake & Lookup</h2>
              <p className="text-xs text-slate-500">Query indexed EMPI or register a new visit</p>
            </div>
            <button
              type="button"
              className="rounded-lg px-2 py-1 text-xs font-semibold text-slate-500 hover:bg-slate-100 hover:text-slate-800"
              onClick={() => {
                setForm(EMPTY);
                try {
                  sessionStorage.removeItem(STORAGE_KEY);
                } catch {
                  /* ignore */
                }
                match.reset();
                add.reset();
              }}
            >
              Reset
            </button>
          </div>

          {/* 1-click Demo Cases */}
          <div>
            <p className="mb-1.5 text-[11px] font-semibold tracking-wider text-slate-500 uppercase">Quick clinical test cases</p>
            <div className="flex flex-wrap gap-1.5">
              {PRESETS.map((p) => (
                <button
                  key={p.label}
                  type="button"
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-700 transition hover:border-sky-300 hover:bg-sky-50 hover:text-sky-900"
                  onClick={() => {
                    const next = { ...EMPTY, ...p.values };
                    setForm(next);
                    add.reset();
                    match.mutate(toRecord(next));
                  }}
                >
                  <span className="font-semibold">{p.label}</span>
                  <span className="rounded bg-white px-1 text-[10px] text-slate-500 ring-1 ring-slate-200">{p.tag}</span>
                </button>
              ))}
            </div>
          </div>

          {GROUPS.map((g) => (
            <fieldset key={g.title} className="space-y-2 border-t border-slate-100 pt-3">
              <legend className="text-[11px] font-semibold tracking-wider text-slate-400 uppercase">{g.title}</legend>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {g.fields.map((f) => {
                  const full = f.key === "address_line1" || f.key === "phone" || f.key === "external_health_id";
                  return (
                    <label key={f.key} className={`block text-sm ${full ? "sm:col-span-2" : ""}`}>
                      <span className="text-xs font-medium text-slate-600">{f.label}</span>
                      {f.key === "sex" ? (
                        <select
                          className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                          value={form.sex}
                          onChange={set("sex")}
                        >
                          <option value="">unknown</option>
                          <option value="F">Female (F)</option>
                          <option value="M">Male (M)</option>
                        </select>
                      ) : (
                        <input
                          className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm placeholder:text-slate-400"
                          type={f.key === "dob" ? "date" : "text"}
                          placeholder={f.placeholder}
                          value={form[f.key]}
                          onChange={set(f.key)}
                        />
                      )}
                    </label>
                  );
                })}
              </div>
            </fieldset>
          ))}

          <div className="flex flex-wrap gap-2 border-t border-slate-100 pt-3">
            <button
              className="flex-1 rounded-xl bg-sky-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-sky-700"
              disabled={match.isPending}
            >
              {match.isPending ? "Searching index…" : "Find matches"}
            </button>
            <button
              type="button"
              className="rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
              disabled={add.isPending}
              onClick={() => add.mutate(toRecord(form))}
              title="Store this record and link it incrementally"
            >
              {add.isPending ? "Linking…" : "Add & link"}
            </button>
          </div>
        </form>
      </Card>

      {/* Results & Decision Trace */}
      <div className="space-y-4">
        <ErrorNote error={match.error ?? add.error} />

        {add.data && (
          <Card className="border-sky-300 bg-sky-50/80">
            <p className="text-sm text-slate-800">
              Stored as record <b>#{add.data.record_id}</b>:{" "}
              {add.data.action === "attached"
                ? "linked to an existing entity"
                : add.data.action === "new_entity"
                  ? "no match found, new entity created"
                  : "ambiguous match — new entity created and flagged for stewardship review"}{" "}
              (
              <button className="font-semibold text-sky-700 underline" onClick={() => onOpenEntity(add.data.entity_id)}>
                Entity #{add.data.entity_id}
              </button>
              {add.data.best_score != null && `, score ${add.data.best_score.toFixed(3)}`}).
            </p>
          </Card>
        )}

        {!match.data && !add.data && !match.error && (
          <EmptyState
            title="Ready to resolve patient identity"
            description="Enter demographics, contact details, or health identifiers on the left—or click a quick clinical test case to inspect blocking passes, calibrated scores, and feature explanations."
          />
        )}

        {match.data && (
          <>
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-600 shadow-xs">
              <div className="flex items-center gap-2">
                <span className="inline-block h-2 w-2 rounded-full bg-emerald-500" aria-hidden />
                <span>
                  <b>{match.data.candidates_scored}</b> blocked candidates scored in <b>{match.data.took_ms} ms</b>
                </span>
              </div>
              <div className="font-mono text-[11px] text-slate-500">
                auto-match ≥ {String(match.data.thresholds.t_review_high)} · review ≥ {String(match.data.thresholds.t_review_low)}
              </div>
            </div>

            {relevant.length === 0 && (
              <EmptyState
                title="No likely match found"
                description="All blocked candidates scored below the review threshold. Use “Add & link” to create a new canonical patient entity."
              />
            )}

            {relevant.map((m) => entityCard(m))}

            {rest.length > 0 && (
              <details className="rounded-2xl border border-slate-200 bg-white p-4 text-sm shadow-xs">
                <summary className="cursor-pointer font-semibold text-slate-700">
                  {rest.length} low-confidence candidate{rest.length === 1 ? "" : "s"} below review threshold
                </summary>
                <div className="mt-4 space-y-4">{rest.map((m) => entityCard(m))}</div>
              </details>
            )}
          </>
        )}
      </div>
    </div>
  );
}
