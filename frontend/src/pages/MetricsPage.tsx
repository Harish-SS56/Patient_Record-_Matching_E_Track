import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Card, ErrorNote } from "../components/ui";

type Row = Record<string, unknown>;
const num = (x: number) => (Number.isInteger(x) ? String(x) : x.toFixed(5));
const pct = (x: unknown) => (typeof x === "number" ? (x * 100).toFixed(2) + "%" : "–");

function Prf({ title, r }: { title: string; r: Row | undefined }) {
  if (!r) return null;
  return (
    <tr className="border-t border-slate-100">
      <td className="py-1.5 pr-4">{title}</td>
      <td className="pr-4">{pct(r.precision)}</td>
      <td className="pr-4">{pct(r.recall)}</td>
      <td className="font-medium">{pct(r.f1)}</td>
    </tr>
  );
}

export default function MetricsPage() {
  const q = useQuery({ queryKey: ["metrics"], queryFn: api.metrics });
  const v = useQuery({ queryKey: ["version"], queryFn: api.version });
  const report = q.data?.dev_report as Row | null | undefined;
  return (
    <div className="space-y-4">
      <ErrorNote error={q.error} />
      <Card>
        <h2 className="mb-2 font-medium">Pairwise precision / recall / F1 on the dev partition</h2>
        {report ? (
          <table className="text-sm">
            <thead>
              <tr className="text-left text-xs uppercase text-slate-500">
                <th className="pr-4 font-medium">method</th><th className="pr-4 font-medium">precision</th>
                <th className="pr-4 font-medium">recall</th><th className="font-medium">F1</th>
              </tr>
            </thead>
            <tbody>
              <Prf title="E0 exact match (given + family + date of birth)" r={report.E0_exact_match as Row} />
              <Prf title="E1 hand-tuned rules" r={report.E1_rules as Row} />
              <Prf title="Model, connected components" r={report.E2_model_components_only as Row} />
              <Prf title="Model + consistent clustering (shipped)" r={report.E2_model_consistent_clusters as Row} />
            </tbody>
          </table>
        ) : (
          <p className="text-sm text-slate-600">No evaluation report found. Run <code>python -m linkage evaluate --partition dev</code>.</p>
        )}
      </Card>
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <h3 className="mb-2 font-medium">Thresholds</h3>
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 text-sm">
            {Object.entries(v.data?.thresholds ?? {}).map(([k, x]) => (
              <div key={k} className="contents"><dt className="text-slate-600">{k}</dt><dd>{typeof x === "number" ? num(x) : String(x)}</dd></div>
            ))}
          </dl>
        </Card>
        <Card>
          <h3 className="mb-2 font-medium">Model</h3>
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 text-sm">
            {Object.entries(q.data?.model_metrics ?? {})
              .filter(([, x]) => typeof x === "number")
              .map(([k, x]) => (
                <div key={k} className="contents"><dt className="text-slate-600">{k}</dt><dd>{num(Number(x))}</dd></div>
              ))}
          </dl>
        </Card>
      </div>
    </div>
  );
}
