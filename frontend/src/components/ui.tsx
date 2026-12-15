import type { ReactNode } from "react";
import type { Reason, RecordView } from "../api/client";

export function Badge({ decision }: { decision: "match" | "review" | "no_match" }) {
  const cfg = {
    match: {
      cls: "bg-emerald-50 text-emerald-800 ring-emerald-300/80",
      dot: "bg-emerald-500",
      label: "match",
    },
    review: {
      cls: "bg-amber-50 text-amber-900 ring-amber-300/80",
      dot: "bg-amber-500",
      label: "needs review",
    },
    no_match: {
      cls: "bg-slate-100 text-slate-700 ring-slate-300/80",
      dot: "bg-slate-400",
      label: "no match",
    },
  }[decision];
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ${cfg.cls}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${cfg.dot}`} aria-hidden />
      {cfg.label}
    </span>
  );
}

export function SourceTag({ source }: { source: string }) {
  const colors: Record<string, string> = {
    HOSP: "bg-sky-50 text-sky-900 ring-sky-200",
    CLINIC: "bg-violet-50 text-violet-900 ring-violet-200",
    PHARM: "bg-teal-50 text-teal-900 ring-teal-200",
    CLAIMS: "bg-orange-50 text-orange-900 ring-orange-200",
    TELEHEALTH: "bg-indigo-50 text-indigo-900 ring-indigo-200",
    API: "bg-slate-100 text-slate-800 ring-slate-200",
  };
  return (
    <span
      className={`inline-flex items-center rounded-md px-2 py-0.5 text-[11px] font-bold tracking-wider uppercase ring-1 ${colors[source] ?? colors.API}`}
    >
      {source}
    </span>
  );
}

export function ScoreBar({ score }: { score: number }) {
  const pct = Math.max(0, Math.min(100, Math.round(score * 100)));
  const barColor =
    score >= 0.9 ? "bg-emerald-500" : score >= 0.306 ? "bg-amber-500" : "bg-slate-400";
  const textColor =
    score >= 0.9 ? "text-emerald-800" : score >= 0.306 ? "text-amber-900" : "text-slate-600";
  return (
    <div className="flex items-center gap-2.5" aria-label={`Match score ${score.toFixed(3)}`}>
      <div className="h-2 w-24 overflow-hidden rounded-full bg-slate-100 ring-1 ring-slate-200/80">
        <div className={`h-full rounded-full transition-all duration-300 ${barColor}`} style={{ width: `${pct}%` }} />
      </div>
      <span className={`font-mono text-xs font-semibold tabular-nums ${textColor}`}>{score.toFixed(3)}</span>
    </div>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs ${className}`}>
      {children}
    </section>
  );
}

export function KpiTile({
  label,
  value,
  sub,
  accent = "sky",
}: {
  label: string;
  value: string;
  sub?: string;
  accent?: "emerald" | "sky" | "amber" | "slate";
}) {
  const accentMap = {
    emerald: "border-t-emerald-500 text-emerald-700",
    sky: "border-t-sky-600 text-sky-800",
    amber: "border-t-amber-500 text-amber-800",
    slate: "border-t-slate-400 text-slate-700",
  }[accent];
  return (
    <Card className={`border-t-4 ${accentMap}`}>
      <p className="text-[11px] font-semibold tracking-wider text-slate-500 uppercase">{label}</p>
      <p className="mt-1.5 text-2xl font-bold tracking-tight tabular-nums">{value}</p>
      {sub && <p className="mt-1 text-xs text-slate-500">{sub}</p>}
    </Card>
  );
}

export function ErrorNote({ error }: { error: unknown }) {
  if (!error) return null;
  const msg = error instanceof Error ? error.message : String(error);
  return (
    <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-900">
      <span className="mt-0.5 inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-rose-600 text-[10px] font-bold text-white" aria-hidden>
        !
      </span>
      <span>{msg}</span>
    </div>
  );
}

export function Toast({ message, onDismiss }: { message: string | null; onDismiss: () => void }) {
  if (!message) return null;
  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed right-5 bottom-5 z-50 flex max-w-md items-center gap-3 rounded-xl border border-emerald-400/50 bg-slate-900 px-4 py-3 text-sm text-white shadow-xl"
    >
      <span
        className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-emerald-500 text-xs font-bold text-slate-950"
        aria-hidden
      >
        ✓
      </span>
      <span className="flex-1 font-medium">{message}</span>
      <button
        type="button"
        onClick={onDismiss}
        className="rounded-md px-1.5 py-0.5 text-xs text-slate-400 hover:bg-slate-800 hover:text-white"
        aria-label="Dismiss notification"
      >
        ✕
      </button>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <Card className="flex flex-col items-center justify-center border-dashed border-slate-300 bg-white/80 py-12 text-center">
      <svg
        className="mb-3.5 h-16 w-16 text-slate-300"
        viewBox="0 0 64 64"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
      >
        <rect x="10" y="10" width="34" height="44" rx="6" stroke="currentColor" strokeWidth="2.2" fill="#f8fafc" />
        <path d="M22 22h10M27 17v10" stroke="#0d9488" strokeWidth="2.5" strokeLinecap="round" />
        <line x1="18" y1="35" x2="36" y2="35" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
        <line x1="18" y1="42" x2="30" y2="42" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
        <circle cx="45" cy="43" r="10" fill="#ecfeff" stroke="#0284c7" strokeWidth="2.2" />
        <line x1="52" y1="50" x2="58" y2="56" stroke="#0284c7" strokeWidth="2.5" strokeLinecap="round" />
      </svg>
      <h3 className="text-base font-semibold text-slate-800">{title}</h3>
      <p className="mt-1.5 max-w-md text-sm leading-relaxed text-slate-500">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </Card>
  );
}

export function Reasons({ reasons }: { reasons: Reason[] }) {
  if (!reasons.length) return null;
  const max = Math.max(...reasons.map((r) => Math.abs(r.effect)), 1);
  const style = {
    match: { bar: "bg-emerald-500", mark: "+", label: "supports a match: ", badge: "bg-emerald-50 text-emerald-800 ring-emerald-200" },
    no_match: { bar: "bg-rose-500", mark: "−", label: "argues against a match: ", badge: "bg-rose-50 text-rose-800 ring-rose-200" },
    neutral: { bar: "bg-slate-300", mark: "·", label: "nothing to compare: ", badge: "bg-slate-100 text-slate-500 ring-slate-200" },
  } as const;
  return (
    <ul className="space-y-2 text-sm" aria-label="Why the model scored this pair">
      {reasons.map((r) => {
        const st = style[r.direction];
        const signEffect = r.effect > 0 ? `+${r.effect.toFixed(2)}` : r.effect.toFixed(2);
        return (
          <li key={r.feature} className="flex flex-wrap items-center gap-2 rounded-lg bg-slate-50/70 px-2.5 py-1.5">
            <span className="w-36 shrink-0 text-xs font-semibold text-slate-600">{r.feature}</span>
            <span
              className={`h-2 shrink-0 rounded-full ${st.bar}`}
              style={{ width: `${r.direction === "neutral" ? 8 : Math.max(8, (Math.abs(r.effect) / max) * 80)}px` }}
              aria-hidden
            />
            <span className={`flex-1 text-xs sm:text-sm ${r.direction === "neutral" ? "text-slate-500" : "text-slate-800"}`}>
              <span className="sr-only">{st.label}</span>
              {st.mark} {r.text}
            </span>
            {r.direction !== "neutral" && (
              <span
                className={`rounded px-1.5 py-0.5 font-mono text-[11px] font-semibold tabular-nums ring-1 ${st.badge}`}
                title="Log-odds contribution"
              >
                {signEffect}
              </span>
            )}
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
  ["external_health_id", "external health id"],
  ["source_system", "source"],
];

/** Two records side by side; fields that differ are highlighted so the reviewer's eye goes straight to them. */
export function CompareTable({ a, b }: { a: RecordView; b: RecordView }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200/80">
      <table className="w-full table-fixed border-collapse text-sm">
        <thead>
          <tr className="border-b border-slate-200 bg-slate-50/90 text-left text-[11px] tracking-wider text-slate-500 uppercase">
            <th className="w-32 px-3 py-2 font-semibold">field</th>
            <th className="px-3 py-2 font-semibold">record #{a.record_id}</th>
            <th className="px-3 py-2 font-semibold">record #{b.record_id}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 bg-white">
          {FIELDS.map(([key, label]) => {
            const va = a[key] ?? "";
            const vb = b[key] ?? "";
            if (key === "external_health_id" && va === "" && vb === "") return null;
            const differs = key !== "source_system" && va !== vb && va !== "" && vb !== "";
            const missing = (va === "") !== (vb === "");
            return (
              <tr key={key} className={differs ? "bg-amber-50/90" : "hover:bg-slate-50/70"}>
                <td className="px-3 py-2 text-xs font-medium text-slate-500">{label}</td>
                <td className="px-3 py-2 break-words text-slate-800">
                  {key === "source_system" && va ? (
                    <SourceTag source={String(va)} />
                  ) : (
                    String(va) || <span className="text-slate-400">—</span>
                  )}
                </td>
                <td className="px-3 py-2 break-words text-slate-800">
                  {key === "source_system" && vb ? (
                    <SourceTag source={String(vb)} />
                  ) : (
                    String(vb) || <span className="text-slate-400">—</span>
                  )}
                  {differs && (
                    <span className="ml-2 inline-block rounded-md bg-amber-100 px-1.5 py-0.5 text-[11px] font-semibold text-amber-900 ring-1 ring-amber-300/70">
                      differs
                    </span>
                  )}
                  {missing && (
                    <span className="ml-2 inline-block rounded-md bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-600 ring-1 ring-slate-200">
                      one side missing
                    </span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function RecordLine({ r }: { r: RecordView }) {
  const fullName = [r.given_name, r.middle_initial, r.family_name].filter(Boolean).join(" ") || "(no name)";
  const meta = [
    r.dob,
    r.sex,
    r.phone,
    [r.street, r.city, r.state, r.postal].filter(Boolean).join(", "),
    r.external_health_id ? `ABHA ${r.external_health_id}` : null,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-sm">
      <SourceTag source={r.source_system} />
      <span className="font-semibold text-slate-900 capitalize">{fullName}</span>
      <span className="text-slate-600">{meta}</span>
      <span className="font-mono text-xs text-slate-400">#{r.record_id}</span>
    </div>
  );
}
