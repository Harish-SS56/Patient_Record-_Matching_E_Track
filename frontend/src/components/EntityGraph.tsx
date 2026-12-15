import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type EntityGraph as Graph, type GraphEdge, type Suggestion } from "../api/client";
import { SuggestionCard } from "./ai";
import { COLORS } from "./charts";
import { Card, CompareTable, ErrorNote, Reasons } from "./ui";

const SOURCE_COLOR: Record<string, string> = {
  HOSP: COLORS.blue,
  CLINIC: COLORS.orange,
  PHARM: COLORS.aqua,
  CLAIMS: "#ee7fac",
  API: "#6a4ce2",
};

const BAND_STYLE = {
  match: { stroke: "#059669", label: "confident match (links automatically)" },
  review: { stroke: "#d97706", label: "uncertain (needs a human)" },
  no_match: { stroke: "#94a3b8", label: "unlikely to be the same person" },
} as const;

const W = 560;
const H = 360;

function PairPanel({ a, b, aiEnabled }: { a: number; b: number; aiEnabled: boolean }) {
  const pair = useQuery({ queryKey: ["pair", a, b], queryFn: () => api.pair(a, b) });
  const [sug, setSug] = useState<Suggestion | null>(null);
  const ask = useMutation({ mutationFn: (refresh: boolean) => api.suggest(a, b, refresh), onSuccess: setSug });
  const p = pair.data;
  const s = sug ?? p?.suggestion ?? null;
  return (
    <Card>
      <ErrorNote error={pair.error} />
      {p && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <h3 className="font-medium">Records {p.record_a.record_id} and {p.record_b.record_id}</h3>
            <span>model score <b>{p.score.toFixed(3)}</b></span>
            <span className="text-slate-600">{p.same_entity ? "in the same entity" : "in different entities"}</span>
            {p.human_decision && <span className="rounded bg-slate-100 px-1.5 text-xs">a reviewer said: {String(p.human_decision.verdict)}</span>}
          </div>
          <div className="grid gap-5 md:grid-cols-2">
            <CompareTable a={p.record_a} b={p.record_b} />
            <Reasons reasons={p.reasons} />
          </div>
          {s ? (
            <SuggestionCard s={s} />
          ) : (
            <button
              className="rounded border border-indigo-300 bg-indigo-50 px-3 py-1.5 text-sm font-medium text-indigo-900 hover:bg-indigo-100"
              disabled={ask.isPending || !aiEnabled}
              title={aiEnabled ? "" : "AI assistance is off: set ANTHROPIC_API_KEY on the server"}
              onClick={() => ask.mutate(false)}
            >
              {ask.isPending ? "Thinking…" : "Ask AI about this pair"}
            </button>
          )}
          <ErrorNote error={ask.error} />
        </div>
      )}
    </Card>
  );
}

/** The records of one entity as a ring; each line is the model's score for that pair of records. */
export default function EntityGraph({ graph, aiEnabled }: { graph: Graph; aiEnabled: boolean }) {
  const [selected, setSelected] = useState<GraphEdge | null>(null);
  const [showWeak, setShowWeak] = useState(false);
  const [hoverNode, setHoverNode] = useState<number | null>(null);
  const n = graph.nodes.length;
  const R = n <= 1 ? 0 : Math.min(150, 40 + n * 12);
  const pos = new Map(graph.nodes.map((node, i) => {
    const ang = (2 * Math.PI * i) / Math.max(n, 1) - Math.PI / 2;
    return [node.record_id, { x: W / 2 + R * Math.cos(ang), y: H / 2 + R * Math.sin(ang), ang }] as const;
  }));
  const lowT = graph.thresholds.t_review_low ?? 0.3;
  const edges = graph.edges.filter((e) => showWeak || e.score >= lowT || e.decision);
  const weak = graph.edges.length - graph.edges.filter((e) => e.score >= lowT || e.decision).length;
  const sources = [...new Set(graph.nodes.map((x) => x.source_system))];
  const node = hoverNode != null ? graph.nodes.find((x) => x.record_id === hoverNode) : null;

  return (
    <div className="space-y-3">
      <Card>
        <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-medium">How the records relate</h3>
          <label className="flex items-center gap-1.5 text-xs text-slate-600">
            <input type="checkbox" checked={showWeak} onChange={(e) => setShowWeak(e.target.checked)} />
            show {weak} weak link{weak === 1 ? "" : "s"} (score below {lowT})
          </label>
        </div>
        <p className="mb-2 text-sm text-slate-600">
          Each dot is a record, each line the model's score for that pair. Click a line to see why. A record joined to the group by only weak
          lines is the one to check.
          {graph.truncated && ` Showing ${n} of ${graph.total_records} records.`}
        </p>
        <ul className="mb-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-700" aria-label="Legend">
          {sources.map((s) => (
            <li key={s} className="flex items-center gap-1.5"><span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: SOURCE_COLOR[s] ?? COLORS.gray }} />{s}</li>
          ))}
          {(["match", "review", "no_match"] as const).map((b) => (
            <li key={b} className="flex items-center gap-1.5">
              <svg width="18" height="6" aria-hidden><line x1="0" y1="3" x2="18" y2="3" stroke={BAND_STYLE[b].stroke} strokeWidth="2.5" strokeDasharray={b === "no_match" ? "3 3" : undefined} /></svg>
              {BAND_STYLE[b].label}
            </li>
          ))}
        </ul>
        <div className="relative">
          <svg viewBox={`0 0 ${W} ${H}`} className="mx-auto w-full max-w-xl" role="img" aria-label={`Similarity graph of the ${n} records in entity ${graph.entity_id}`}>
            {edges.map((e) => {
              const p = pos.get(e.a), q = pos.get(e.b);
              if (!p || !q) return null;
              const st = BAND_STYLE[e.band];
              const on = selected && selected.a === e.a && selected.b === e.b;
              const dim = hoverNode != null && e.a !== hoverNode && e.b !== hoverNode;
              return (
                <g key={`${e.a}-${e.b}`} opacity={dim ? 0.12 : 1} className="cursor-pointer" onClick={() => setSelected(e)}>
                  <line x1={p.x} y1={p.y} x2={q.x} y2={q.y} stroke="transparent" strokeWidth="12" />
                  <line x1={p.x} y1={p.y} x2={q.x} y2={q.y} stroke={st.stroke} strokeWidth={on ? 5 : 1 + e.score * 2.5} strokeDasharray={e.band === "no_match" ? "3 4" : undefined} strokeLinecap="round" />
                  {e.decision && (
                    <text x={(p.x + q.x) / 2} y={(p.y + q.y) / 2 - 4} textAnchor="middle" fontSize="10" fill="#0f172a" stroke="#fff" strokeWidth="3" paintOrder="stroke">
                      {e.decision.verdict === "same" ? "✓ same" : e.decision.verdict === "different" ? "✗ different" : "?"}
                    </text>
                  )}
                </g>
              );
            })}
            {graph.nodes.map((nd) => {
              const p = pos.get(nd.record_id)!;
              const out = n > 1 ? 24 : 0;
              const lx = p.x + Math.cos(p.ang) * out;
              const ly = p.y + Math.sin(p.ang) * out;
              return (
                <g key={nd.record_id} onMouseEnter={() => setHoverNode(nd.record_id)} onMouseLeave={() => setHoverNode(null)}>
                  <circle cx={p.x} cy={p.y} r="9" fill={SOURCE_COLOR[nd.source_system] ?? COLORS.gray} stroke="#fff" strokeWidth="2" />
                  <text x={lx} y={ly + 3} textAnchor={Math.abs(Math.cos(p.ang)) < 0.3 ? "middle" : Math.cos(p.ang) > 0 ? "start" : "end"} fontSize="10.5" fill="#334155">
                    {nd.record_id}
                  </text>
                </g>
              );
            })}
          </svg>
          {node && (
            <div className="pointer-events-none absolute left-2 top-2 rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs shadow-md">
              <div className="font-medium">{[node.given_name, node.middle_initial, node.family_name].filter(Boolean).join(" ") || "(no name)"} · {node.source_system} #{node.record_id}</div>
              <div className="text-slate-600">{[node.dob, node.sex, node.phone, node.city].filter(Boolean).join(" · ")}</div>
            </div>
          )}
        </div>
      </Card>
      {selected ? (
        <PairPanel key={`${selected.a}-${selected.b}`} a={selected.a} b={selected.b} aiEnabled={aiEnabled} />
      ) : (
        n > 1 && <p className="text-sm text-slate-500">Click a line between two records to compare them.</p>
      )}
    </div>
  );
}
