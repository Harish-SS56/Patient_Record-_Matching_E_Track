import type { Reason, RecordView } from "../api/client";
import { cn } from "../lib/cn";
import { Badge } from "../ui";

/** Why the model scored a pair the way it did: each feature as a bar, green for evidence for a match and red against, with a sign and words too. */
export function Reasons({ reasons }: { reasons: Reason[] }) {
  if (!reasons.length) return null;
  const max = Math.max(...reasons.map((r) => Math.abs(r.effect)), 1);
  const style = {
    match: { bar: "bg-ok-mid", mark: "+", text: "text-ok-fg", label: "supports a match: " },
    no_match: { bar: "bg-bad-mid", mark: "−", text: "text-bad-fg", label: "argues against a match: " },
    neutral: { bar: "bg-ink-300", mark: "·", text: "text-ink-600", label: "nothing to compare: " },
  } as const;
  return (
    <ul className="space-y-1.5 text-sm" aria-label="Why the model scored this pair">
      {reasons.map((r) => {
        const st = style[r.direction];
        return (
          <li key={r.feature} className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
            <span className="w-full shrink-0 truncate text-ink-600 sm:w-44" title={r.feature}>{r.feature.replace(/_/g, " ")}</span>
            <span
              className={cn("h-2 shrink-0 rounded-full", st.bar)}
              style={{ width: `${r.direction === "neutral" ? 8 : Math.max(6, (Math.abs(r.effect) / max) * 96)}px` }}
              aria-hidden
            />
            <span className={cn("min-w-0 flex-1", st.text)}>
              <span className="sr-only">{st.label}</span>
              <span aria-hidden>{st.mark} </span>
              {r.text}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

const FIELDS: [keyof RecordView, string][] = [
  ["given_name", "Given name"],
  ["family_name", "Family name"],
  ["middle_initial", "Middle initial"],
  ["dob", "Date of birth"],
  ["sex", "Sex"],
  ["phone", "Phone"],
  ["street", "Street"],
  ["city", "City"],
  ["state", "State"],
  ["postal", "Postal code"],
  ["source_system", "Source"],
];

/** Two records side by side. Fields that differ are shaded and say so in words, so the reviewer's eye goes straight to them. */
export function CompareTable({ a, b }: { a: RecordView; b: RecordView }) {
  return (
    <table className="w-full table-fixed border-collapse text-sm">
      <thead>
        <tr className="text-left text-xs font-medium uppercase tracking-wide text-ink-600">
          <th scope="col" className="w-28 py-1.5 font-medium">Field</th>
          <th scope="col" className="py-1.5 font-medium">Record {a.record_id}</th>
          <th scope="col" className="py-1.5 font-medium">Record {b.record_id}</th>
        </tr>
      </thead>
      <tbody>
        {FIELDS.map(([key, label]) => {
          const va = a[key] ?? "";
          const vb = b[key] ?? "";
          const differs = key !== "source_system" && va !== vb && va !== "" && vb !== "";
          const missing = key !== "source_system" && (va === "") !== (vb === "");
          return (
            <tr key={key} className={cn("border-t border-line", differs && "bg-warn-bg/70")}>
              <th scope="row" className="py-1.5 pr-2 text-left font-normal text-ink-600">{label}</th>
              <td className="break-words py-1.5 pr-2">{String(va) || <span className="text-ink-500">—</span>}</td>
              <td className="break-words py-1.5">
                {String(vb) || <span className="text-ink-500">—</span>}
                {differs && <Badge tone="warn" className="ml-2 align-middle">differs</Badge>}
                {missing && <span className="ml-2 text-xs text-ink-600">one side missing</span>}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

export function RecordLine({ r }: { r: RecordView }) {
  const name = [r.given_name, r.middle_initial, r.family_name].filter(Boolean).join(" ") || "(no name)";
  const rest = [r.dob, r.sex, r.phone, [r.street, r.city, r.state].filter(Boolean).join(", ")].filter(Boolean).join(" · ");
  return (
    <div className="text-sm">
      <span className="font-semibold text-ink-900">{name}</span>
      {rest && <span className="ml-2 text-ink-700">{rest}</span>}
      <span className="ml-2 whitespace-nowrap text-xs text-ink-600">{r.source_system} #{r.record_id}</span>
    </div>
  );
}
