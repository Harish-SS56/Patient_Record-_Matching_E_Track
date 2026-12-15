import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Card, ErrorNote, KpiTile } from "../components/ui";

type Row = Record<string, unknown>;
const num = (x: number) => (Number.isInteger(x) ? String(x) : x.toFixed(5));
const pct = (x: unknown) => (typeof x === "number" ? (x * 100).toFixed(2) + "%" : "–");

function Prf({ title, r, highlight = false }: { title: string; r: Row | undefined; highlight?: boolean }) {
  if (!r) return null;
  const f1 = typeof r.f1 === "number" ? Math.round(r.f1 * 100) : 0;
  return (
    <tr className={`border-t border-slate-100 ${highlight ? "bg-emerald-50/70 font-semibold" : "hover:bg-slate-50/70"}`}>
      <td className="py-2.5 pr-4 text-slate-800">{title}</td>
      <td className="pr-4 font-mono tabular-nums">{pct(r.precision)}</td>
      <td className="pr-4 font-mono tabular-nums">{pct(r.recall)}</td>
      <td className="pr-4 font-mono font-bold tabular-nums text-slate-900">{pct(r.f1)}</td>
      <td className="w-32">
        <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
          <div className={`h-full rounded-full ${highlight ? "bg-emerald-500" : "bg-sky-500"}`} style={{ width: `${f1}%` }} />
        </div>
      </td>
    </tr>
  );
}

export default function MetricsPage() {
  const q = useQuery({ queryKey: ["metrics"], queryFn: api.metrics });
  const v = useQuery({ queryKey: ["version"], queryFn: api.version });
  const report = q.data?.dev_report as Row | null | undefined;
  const shipped = report?.E2_model_consistent_clusters as Row | undefined;
  const e0 = report?.E0_exact_match as Row | undefined;

  const lift =
    typeof shipped?.f1 === "number" && typeof e0?.f1 === "number"
      ? `+${((shipped.f1 - e0.f1) * 100).toFixed(2)} pts vs E0`
      : undefined;

  return (
    <div className="space-y-5">
      <ErrorNote error={q.error} />

      {shipped && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiTile label="Shipped Pairwise F1 (dev)" value={pct(shipped.f1)} sub={lift} accent="emerald" />
          <KpiTile label="Pairwise Precision" value={pct(shipped.precision)} sub="Lookalike guard active" accent="sky" />
          <KpiTile label="Pairwise Recall" value={pct(shipped.recall)} sub="9-pass indexed blocking" accent="sky" />
          <KpiTile label="Exact-Match Baseline (E0)" value={pct(e0?.f1)} sub="Given + family + DOB" accent="slate" />
        </div>
      )}

      <Card>
        <h2 className="mb-3 text-base font-bold text-slate-900">Benchmark Comparison (Dev Partition)</h2>
        {report ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-[11px] tracking-wider text-slate-500 uppercase">
                  <th className="py-2 pr-4 font-semibold">Method</th>
                  <th className="pr-4 font-semibold">Precision</th>
                  <th className="pr-4 font-semibold">Recall</th>
                  <th className="pr-4 font-semibold">Pairwise F1</th>
                  <th className="font-semibold">F1 Bar</th>
                </tr>
              </thead>
              <tbody>
                <Prf title="E0 exact match (given + family + date of birth)" r={report.E0_exact_match as Row} />
                <Prf title="E1 hand-tuned rules" r={report.E1_rules as Row} />
                <Prf title="Model, connected components" r={report.E2_model_components_only as Row} />
                <Prf title="Model + consistent clustering (shipped)" r={report.E2_model_consistent_clusters as Row} highlight />
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm text-slate-600">
            No evaluation report found. Run <code>python -m linkage evaluate --partition dev</code>.
          </p>
        )}
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <h3 className="mb-3 text-sm font-bold tracking-wide text-slate-800 uppercase">Decision Thresholds</h3>
          <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
            {Object.entries(v.data?.thresholds ?? {}).map(([k, x]) => (
              <div key={k} className="contents">
                <dt className="text-slate-600">{k}</dt>
                <dd className="font-mono font-medium tabular-nums text-slate-900">{typeof x === "number" ? num(x) : String(x)}</dd>
              </div>
            ))}
          </dl>
        </Card>
        <Card>
          <h3 className="mb-3 text-sm font-bold tracking-wide text-slate-800 uppercase">Model Telemetry</h3>
          <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
            {Object.entries(q.data?.model_metrics ?? {})
              .filter(([, x]) => typeof x === "number")
              .map(([k, x]) => (
                <div key={k} className="contents">
                  <dt className="text-slate-600">{k}</dt>
                  <dd className="font-mono font-medium tabular-nums text-slate-900">{num(Number(x))}</dd>
                </div>
              ))}
          </dl>
        </Card>
      </div>
    </div>
  );
}
