import { CheckCircle2, Link2 } from "lucide-react";

/**
 * An illustration of one decision, drawn in HTML so it needs no image: two source records that differ in spelling and format, the
 * score the model gives them and the reasons. The people and numbers are invented for the picture.
 */
export function MatchCardVisual() {
  const rows: [string, string, string, "same" | "close"][] = [
    ["Name", "Mikey Walkr", "Michael Walker", "close"],
    ["Born", "28/01/1981", "1981-01-28", "same"],
    ["Phone", "(555) 010-2299", "5550102299", "same"],
    ["Street", "12 Elm St.", "12 Elm Street", "close"],
  ];
  return (
    <figure className="relative mx-auto w-full max-w-xl animate-float" aria-label="An example of two records matched">
      <div className="rounded-2xl border border-white/15 bg-white/[0.07] p-4 shadow-pop backdrop-blur sm:p-5">
        <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3">
          <div className="rounded-xl bg-white p-3 text-ink-900">
            <p className="text-[0.7rem] font-semibold uppercase tracking-wide text-info-fg">Hospital record</p>
            <p className="mt-1 font-semibold">Mikey Walkr</p>
          </div>
          <span className="grid size-9 place-items-center rounded-full bg-brand-400 text-ink-950"><Link2 className="size-4" aria-hidden /></span>
          <div className="rounded-xl bg-white p-3 text-ink-900">
            <p className="text-[0.7rem] font-semibold uppercase tracking-wide text-warn-fg">Clinic record</p>
            <p className="mt-1 font-semibold">Michael Walker</p>
          </div>
        </div>
        <dl className="mt-4 divide-y divide-white/10 rounded-xl border border-white/10 bg-ink-950/40 text-sm">
          {rows.map(([field, a, b, kind]) => (
            <div key={field} className="grid grid-cols-[4.5rem_1fr_1fr_auto] items-center gap-2 px-3 py-2">
              <dt className="text-ink-300">{field}</dt>
              <dd className="text-white">{a}</dd>
              <dd className="text-white">{b}</dd>
              <dd className={kind === "same" ? "text-brand-200" : "text-ink-200"}>{kind === "same" ? "✓ same" : "≈ close"}</dd>
            </div>
          ))}
        </dl>
        <div className="mt-4 flex items-center justify-between gap-3 rounded-xl bg-brand-400/15 px-4 py-3 ring-1 ring-brand-300/40">
          <span className="inline-flex items-center gap-2 font-semibold text-white">
            <CheckCircle2 className="size-5 text-brand-200" aria-hidden /> Match
          </span>
          <span className="text-sm text-brand-100">score <b className="tabular-nums text-white">0.97</b> · linked to one patient</span>
        </div>
      </div>
      <figcaption className="mt-3 text-center text-xs text-ink-300">An illustration with invented people. The real screens explain each score field by field.</figcaption>
    </figure>
  );
}
