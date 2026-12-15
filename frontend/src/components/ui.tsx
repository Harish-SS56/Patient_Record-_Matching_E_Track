import type { ReactNode } from "react";
import type { Reason, RecordView } from "../api/client";

export function Badge({ decision }: { decision: "match" | "review" | "no_match" }) {
  const style = {
    match: "bg-emerald-100 text-emerald-900 ring-emerald-300",
    review: "bg-amber-100 text-amber-900 ring-amber-300",
    no_match: "bg-slate-100 text-slate-700 ring-slate-300",
  }[decision];
  const label = { match: "match", review: "needs review", no_match: "no match" }[decision];
  return <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${style}`}>{label}</span>;
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`rounded-lg border border-slate-200 bg-white p-4 shadow-sm ${className}`}>{children}</section>;
}

export function ErrorNote({ error }: { error: unknown }) {
  if (!error) return null;
  const msg = error instanceof Error ? error.message : String(error);
  return (
    <p role="alert" className="rounded border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-900">
      {msg}
    </p>
  );
}

export function Reasons({ reasons }: { reasons: Reason[] }) {
  if (!reasons.length) return null;
  const max = Math.max(...reasons.map((r) => Math.abs(r.effect)), 1);
  const style = {
    match: { bar: "bg-emerald-500", mark: "+", label: "supports a match: " },
    no_match: { bar: "bg-rose-500", mark: "−", label: "argues against a match: " },
    neutral: { bar: "bg-slate-300", mark: "·", label: "nothing to compare: " },
  } as const;
  return (
    <ul className="space-y-1 text-sm" aria-label="Why the model scored this pair">
      {reasons.map((r) => {
        const st = style[r.direction];
        return (
          <li key={r.feature} className="flex items-center gap-2">
            <span className="w-44 shrink-0 text-slate-600">{r.feature}</span>
            <span
              className={`h-2 rounded ${st.bar}`}
              style={{ width: `${r.direction === "neutral" ? 8 : Math.max(4, (Math.abs(r.effect) / max) * 96)}px` }}
              aria-hidden
            />
            <span className={r.direction === "neutral" ? "text-slate-500" : "text-slate-800"}>
              <span className="sr-only">{st.label}</span>
              {st.mark} {r.text}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

const FIELDS: [keyof RecordView, string][] = [
  ["given_name", "given name"],
  ["family_name", "family name"],
  ["middle_initial", "middle initial"],
  ["dob", "date of birth"],
  ["sex", "sex"],
  ["phone", "phone"],
  ["street", "street"],
  ["city", "city"],
  ["state", "state"],
  ["postal", "postal code"],
  ["source_system", "source"],
];

/** Two records side by side; fields that differ are highlighted so the reviewer's eye goes straight to them. */
export function CompareTable({ a, b }: { a: RecordView; b: RecordView }) {
  return (
    <table className="w-full table-fixed border-collapse text-sm">
      <thead>
        <tr className="text-left text-xs uppercase tracking-wide text-slate-500">
          <th className="w-32 py-1 font-medium">field</th>
          <th className="py-1 font-medium">record {a.record_id}</th>
          <th className="py-1 font-medium">record {b.record_id}</th>
        </tr>
      </thead>
      <tbody>
        {FIELDS.map(([key, label]) => {
          const va = a[key] ?? "";
          const vb = b[key] ?? "";
          const differs = key !== "source_system" && va !== vb && va !== "" && vb !== "";
          const missing = (va === "") !== (vb === "");
          return (
            <tr key={key} className={differs ? "bg-amber-50" : ""}>
              <td className="py-1 text-slate-500">{label}</td>
              <td className="py-1 break-words">{String(va) || <span className="text-slate-400">—</span>}</td>
              <td className="py-1 break-words">
                {String(vb) || <span className="text-slate-400">—</span>}
                {differs && <span className="ml-2 text-xs text-amber-800">differs</span>}
                {missing && <span className="ml-2 text-xs text-slate-500">one side missing</span>}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

export function RecordLine({ r }: { r: RecordView }) {
  return (
    <div className="text-sm">
      <span className="font-medium">
        {[r.given_name, r.middle_initial, r.family_name].filter(Boolean).join(" ") || "(no name)"}
      </span>
      <span className="ml-2 text-slate-600">
        {[r.dob, r.sex, r.phone, [r.street, r.city, r.state].filter(Boolean).join(", ")].filter(Boolean).join(" · ")}
      </span>
      <span className="ml-2 text-xs text-slate-500">
        {r.source_system} #{r.record_id}
      </span>
    </div>
  );
}
