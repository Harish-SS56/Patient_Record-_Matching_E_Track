import { useMutation, useQuery } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { useState } from "react";
import { api, type EntityGraph as Graph, type GraphEdge, type Suggestion } from "../api/client";
import { useAuth } from "../app/auth";
import { Badge, Button, Card, ErrorNote, Skeleton } from "../ui";
import { SuggestionCard } from "./ai";
import { COLORS } from "./charts";
import { CompareTable, Reasons } from "./record";

/** One colour per source system (validated for colour-blind separation); the record number beside each dot says the same in text. */
const SOURCE_COLOR: Record<string, string> = {
  HOSP: COLORS.blue,
  CLINIC: COLORS.orange,
  PHARM: COLORS.aqua,
  CLAIMS: COLORS.gold,
  API: COLORS.violet,
};

const BAND_STYLE = {
  match: { stroke: "#1e8a57", label: "confident match (links automatically)" },
  review: { stroke: "#c77a12", label: "uncertain (needs a human)" },
  no_match: { stroke: "#7f9bab", label: "unlikely to be the same person" },
} as const;

const W = 560;
const H = 360;

function PairPanel({ a, b, aiEnabled }: { a: number; b: number; aiEnabled: boolean }) {
  const { canWrite } = useAuth();
  const pair = useQuery({ queryKey: ["pair", a, b], queryFn: () => api.pair(a, b) });
  const [sug, setSug] = useState<Suggestion | null>(null);
  const ask = useMutation({ mutationFn: (refresh: boolean) => api.suggest(a, b, refresh), onSuccess: setSug });
  const p = pair.data;
  const s = sug ?? p?.suggestion ?? null;
  return (
    <Card>
      {pair.isLoading && <Skeleton className="h-40 w-full" />}
      <ErrorNote error={pair.error} />
      {p && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <h3 className="font-semibold text-ink-900">Records {p.record_a.record_id} and {p.record_b.record_id}</h3>
            <span className="text-ink-800">model score <b className="tabular-nums">{p.score.toFixed(3)}</b></span>
            <span className="text-ink-600">{p.same_entity ? "in the same entity" : "in different entities"}</span>
            {p.human_decision && <Badge tone="info">a reviewer said: {String(p.human_decision.verdict)}</Badge>}
          </div>
          <div className="grid gap-6 lg:grid-cols-[1.35fr_1fr]">
            <CompareTable a={p.record_a} b={p.record_b} />
            <Reasons reasons={p.reasons} />
          </div>
          {s ? (
            <SuggestionCard s={s} canApply={false} />
          ) : (
            <Button variant="soft" size="sm" loading={ask.isPending} disabled={!aiEnabled || !canWrite} onClick={() => ask.mutate(false)} icon={<Sparkles className="size-4" aria-hidden />}>
              {ask.isPending ? "Thinking…" : "Ask AI about this pair"}
            </Button>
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
  const pos = new Map(
    graph.nodes.map((node, i) => {
      const ang = (2 * Math.PI * i) / Math.max(n, 1) - Math.PI / 2;
      return [node.record_id, { x: W / 2 + R * Math.cos(ang), y: H / 2 + R * Math.sin(ang), ang }] as const;
    }),
  );
  const lowT = graph.thresholds.t_review_low ?? 0.3;
  const edges = graph.edges.filter((e) => showWeak || e.score >= lowT || e.decision);
  const weak = graph.edges.length - graph.edges.filter((e) => e.score >= lowT || e.decision).length;
  const sources = [...new Set(graph.nodes.map((x) => x.source_system))];
  const node = hoverNode != null ? graph.nodes.find((x) => x.record_id === hoverNode) : null;

  return (
    <div className="space-y-4">
      <Card>
        <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-base font-semibold text-ink-900">How the records relate</h3>
          <label className="flex items-center gap-2 text-xs text-ink-700">
            <input type="checkbox" className="size-4 accent-brand-700" checked={showWeak} onChange={(e) => setShowWeak(e.target.checked)} />
            Show {weak} weak link{weak === 1 ? "" : "s"} (score below {lowT})
          </label>
        </div>
        <p className="mb-3 text-sm text-ink-600">
          Each dot is a record, each line the model's score for that pair. Select a line to see why. A record joined to the group by only weak lines is the
          one to check.
          {graph.truncated && ` Showing ${n} of ${graph.total_records} records.`}
        </p>
        <ul className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-700" aria-label="Legend">
          {sources.map((s) => (
            <li key={s} className="flex items-center gap-1.5">
              <span className="inline-block size-2.5 rounded-full" style={{ background: SOURCE_COLOR[s] ?? COLORS.gray }} />
              {s}
            </li>
          ))}
          {(["match", "review", "no_match"] as const).map((b) => (
            <li key={b} className="flex items-center gap-1.5">
              <svg width="18" height="6" aria-hidden>
                <line x1="0" y1="3" x2="18" y2="3" stroke={BAND_STYLE[b].stroke} strokeWidth="2.5" strokeDasharray={b === "no_match" ? "3 3" : undefined} />
              </svg>
              {BAND_STYLE[b].label}
            </li>
          ))}
        </ul>
        <div className="relative">
          <svg viewBox={`0 0 ${W} ${H}`} className="mx-auto w-full max-w-xl" role="group" aria-label={`Similarity graph of the ${n} records in entity ${graph.entity_id}`}>
            {edges.map((e) => {
              const p = pos.get(e.a);
              const q = pos.get(e.b);
              if (!p || !q) return null;
              const st = BAND_STYLE[e.band];
              const on = selected && selected.a === e.a && selected.b === e.b;
              const dim = hoverNode != null && e.a !== hoverNode && e.b !== hoverNode;
              return (
                <g
                  key={`${e.a}-${e.b}`}
                  opacity={dim ? 0.12 : 1}
                  className="cursor-pointer"
                  role="button"
                  tabIndex={0}
                  aria-label={`Records ${e.a} and ${e.b}, score ${e.score.toFixed(2)}`}
                  onClick={() => setSelected(e)}
                  onKeyDown={(ev) => (ev.key === "Enter" || ev.key === " ") && (ev.preventDefault(), setSelected(e))}
                >
                  <line x1={p.x} y1={p.y} x2={q.x} y2={q.y} stroke="transparent" strokeWidth="12" />
                  <line x1={p.x} y1={p.y} x2={q.x} y2={q.y} stroke={st.stroke} strokeWidth={on ? 5 : 1 + e.score * 2.5} strokeDasharray={e.band === "no_match" ? "3 4" : undefined} strokeLinecap="round" />
                  {e.decision && (
                    <text x={(p.x + q.x) / 2} y={(p.y + q.y) / 2 - 4} textAnchor="middle" fontSize="10" fill="#0a1d27" stroke="#fff" strokeWidth="3" paintOrder="stroke">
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
                  <text x={lx} y={ly + 3} textAnchor={Math.abs(Math.cos(p.ang)) < 0.3 ? "middle" : Math.cos(p.ang) > 0 ? "start" : "end"} fontSize="10.5" fill="#1a3a4e">
                    {nd.record_id}
                  </text>
                </g>
              );
            })}
          </svg>
          {node && (
            <div className="pointer-events-none absolute left-2 top-2 rounded-md border border-line bg-white px-2.5 py-1.5 text-xs shadow-pop">
              <div className="font-medium text-ink-900">
                {[node.given_name, node.middle_initial, node.family_name].filter(Boolean).join(" ") || "(no name)"} · {node.source_system} #{node.record_id}
              </div>
              <div className="text-ink-600">{[node.dob, node.sex, node.phone, node.city].filter(Boolean).join(" · ")}</div>
            </div>
          )}
        </div>
      </Card>
      {selected ? (
        <PairPanel key={`${selected.a}-${selected.b}`} a={selected.a} b={selected.b} aiEnabled={aiEnabled} />
      ) : (
        n > 1 && <p className="text-sm text-ink-600">Select a line between two records to compare them.</p>
      )}
    </div>
  );
}
