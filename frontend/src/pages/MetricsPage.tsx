import { useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { api, type AiExperiment, type DevReport, type Robustness, type Stats } from "../api/client";
import { ChartCard, COLORS, HBars, heat, IntervalChart, Kpi, LineChart, type IntervalRow } from "../components/charts";
import { Card, ErrorNote, Notice, PageHeader, Skeleton } from "../ui";
import { cn } from "../lib/cn";
import { f4, int, pct, titleCase } from "../lib/format";

const VIEWS = ["Overview", "Accuracy", "Robustness", "AI copilot"] as const;
type View = (typeof VIEWS)[number];

const FIELD_LABEL: Record<string, string> = {
  given_norm: "given name",
  family_norm: "family name",
  dob: "date of birth",
  sex: "sex",
  phone10: "phone",
  street_norm: "street",
  postal: "postal code",
  member_prefix: "member no. start",
  member_suffix: "member no. end",
};

const PASS_NAME: Record<string, string> = {
  B1: "B1 · family-name sound + year",
  B2: "B2 · given-name sound + birth date",
  B3: "B3 · same phone",
  B4: "B4 · member-number tail + name/year",
  B5: "B5 · similar names (trigram)",
  B6: "B6 · both names sound alike",
  B7: "B7 · birth date + an initial",
  B8: "B8 · given/family name swapped",
};

const pad = (lo: number, hi: number, p = 0.1): [number, number] => {
  const d = (hi - lo) * p || 0.001;
  return [Math.max(0, lo - d), Math.min(1, hi + d)];
};

function Overview({ stats }: { stats: Stats }) {
  const fields = Object.keys(stats.sources[0]?.completeness ?? {});
  const decisions = stats.review.decisions;
  const decided = Object.values(decisions).reduce((a, b) => a + b, 0);
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Kpi label="Records" value={int(stats.records)} sub={`${stats.sources.length} source systems`} />
        <Kpi label="Patients (entities)" value={int(stats.entities)} sub={`${(stats.records / Math.max(1, stats.entities)).toFixed(2)} records each`} />
        <Kpi label="Waiting for review" value={int(stats.review.backlog)} sub={`score ${stats.review.band[0] ?? "?"} to ${stats.review.band[1] ?? "?"}`} />
        <Kpi label="Reviewed so far" value={int(decided)} sub={decided ? Object.entries(decisions).map(([k, v]) => `${v} ${k}`).join(" · ") : "no decisions yet"} />
      </div>
      <ChartCard
        title="How complete each source is"
        takeaway="Share of records that have each field. Darker is more complete. 0% means the source never carries that field (for example, claims have no street address). Missing values are the main reason two records of one person fail to match."
        table={{ head: ["source", "records", ...fields.map((f) => FIELD_LABEL[f] ?? f)], rows: stats.sources.map((s) => [s.source, int(s.records), ...fields.map((f) => s.completeness[f].toFixed(1) + "%")]) }}
      >
        <div className="overflow-x-auto">
          <table className="w-full border-separate border-spacing-0.5 text-xs">
            <thead>
              <tr className="text-left text-ink-600">
                <th className="px-2 py-1 font-medium">source</th>
                {fields.map((f) => (
                  <th key={f} className="px-1 py-1 text-center font-medium">{FIELD_LABEL[f] ?? f}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {stats.sources.map((s) => (
                <tr key={s.source}>
                  <td className="whitespace-nowrap px-2 py-1 font-medium text-ink-800">{s.source} <span className="font-normal text-ink-600">{int(s.records)}</span></td>
                  {fields.map((f) => (
                    <td key={f} className="rounded px-1 py-1.5 text-center tabular-nums" style={heat(s.completeness[f])}>
                      {s.completeness[f].toFixed(0)}%
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </ChartCard>
      <div className="grid gap-4 md:grid-cols-2">
        <ChartCard title="Records per patient" takeaway="Most patients appear once or twice; a long tail is where linking matters most.">
          <HBars rows={stats.entity_sizes.map((e) => ({ label: `${e.records} record${e.records === "1" ? "" : "s"}`, value: e.entities }))} />
        </ChartCard>
        <ChartCard title="How links were made" takeaway="Batch links come from the offline clustering run; the others from records added through the API.">
          <HBars color={COLORS.orange} rows={Object.entries(stats.link_kinds).map(([k, v]) => ({ label: titleCase(k), value: v }))} />
        </ChartCard>
      </div>
    </div>
  );
}

function Accuracy({ r }: { r: DevReport }) {
  const ci = r.ci;
  const t = r.thresholds;
  const methods: [string, keyof NonNullable<DevReport["ci"]>, string][] = [
    ["Exact match on name + date of birth", "E0_exact_match", COLORS.gray],
    ["Hand-tuned rules", "E1_rules", COLORS.gray],
    ["Model, connected components", "E2_model_components_only", COLORS.blue],
    ["Model + consistent clustering (shipped)", "E2_model_consistent_clusters", COLORS.blue],
  ];
  const rows: IntervalRow[] = methods.map(([label, key, color]) => ({
    label,
    items: [{ series: "pairwise F1", color, value: r[key].f1, lo: ci?.[key].f1[0], hi: ci?.[key].f1[1] }],
  }));
  const c = r.curves;
  const sweep = c?.threshold_sweep ?? [];
  const sweepVals = sweep.flatMap((p) => [p.precision, p.recall, p.f1]);
  // zoom in on the informative end: drop the degenerate "call everything a match" point and the empty far end
  const pr = [...(c?.pr_curve ?? [])].filter((p) => p.recall >= 0.85 && p.precision >= 0.9).sort((a, b) => a.recall - b.recall);
  const recallAt99 = Math.max(0, ...pr.filter((p) => p.precision >= 0.99).map((p) => p.recall));
  const rel = [...(c?.reliability ?? [])].sort((a, b) => a.predicted - b.predicted);
  const wl = c?.review_workload;
  const wlF1 = wl?.curve.map((p) => p.f1) ?? [0.99, 1];
  const passes = Object.entries(r.blocking.passes);
  const ea = r.error_analysis;
  return (
    <div className="space-y-4">
      <ChartCard
        title="Pairwise F1 on the dev partition, with 95% intervals"
        takeaway={`The model finds ${pct(r.E2_model_consistent_clusters.recall)} of true pairs with ${pct(r.E2_model_consistent_clusters.precision)} precision. Exact matching reaches ${pct(r.E0_exact_match.f1, 1)}. Intervals are block-bootstrap over ${int(r.records)} records.`}
        table={{ head: ["method", "precision", "recall", "F1", "F1 95% interval"], rows: methods.map(([label, key]) => [label, pct(r[key].precision), pct(r[key].recall), pct(r[key].f1), ci ? `${pct(ci[key].f1[0])} to ${pct(ci[key].f1[1])}` : "–"]) }}
      >
        <IntervalChart rows={rows} domain={[0.7, 1]} format={(v) => pct(v, 1)} label="Pairwise F1 for four methods with 95% confidence intervals" legend={false} />
      </ChartCard>
      {c && (
        <div className="grid gap-4 md:grid-cols-2">
          <ChartCard
            title="Choosing the link threshold"
            takeaway={`Precision and recall trade off; F1 peaks near the chosen threshold ${t.t_link}.`}
            table={{ head: ["threshold", "precision", "recall", "F1"], rows: sweep.map((p) => [p.t.toFixed(2), f4(p.precision), f4(p.recall), f4(p.f1)]) }}
          >
            <LineChart
              label="Precision, recall and F1 against the link threshold"
              xLabel="threshold"
              yLabel="score"
              xDomain={[sweep[0].t, sweep[sweep.length - 1].t]}
              yDomain={pad(Math.min(...sweepVals), Math.max(...sweepVals))}
              xFormat={(v) => v.toFixed(2)}
              yFormat={(v) => v.toFixed(3)}
              markers={[{ x: t.t_link, label: "chosen" }]}
              series={[
                { name: "precision", color: COLORS.blue, points: sweep.map((p) => ({ x: p.t, y: p.precision })) },
                { name: "recall", color: COLORS.orange, points: sweep.map((p) => ({ x: p.t, y: p.recall })) },
                { name: "F1", color: COLORS.aqua, points: sweep.map((p) => ({ x: p.t, y: p.f1 })), dashed: true },
              ]}
            />
          </ChartCard>
          <ChartCard
            title="Precision against recall"
            takeaway={`Precision stays above 99% until recall reaches ${pct(recallAt99, 2)}. Zoomed in on the top right; the far ends of the curve are not informative.`}
            table={{ head: ["recall", "precision"], rows: pr.map((p) => [f4(p.recall), f4(p.precision)]) }}
          >
            <LineChart
              label="Precision-recall curve of the pair model"
              xLabel="recall"
              yLabel="precision"
              xDomain={[Math.floor(Math.min(...pr.map((p) => p.recall)) * 20) / 20, 1]}
              yDomain={[Math.floor(Math.min(...pr.map((p) => p.precision)) * 100) / 100, 1]}
              xFormat={(v) => v.toFixed(2)}
              yFormat={(v) => v.toFixed(3)}
              series={[{ name: "pair model", color: COLORS.blue, points: pr.map((p) => ({ x: p.recall, y: p.precision })) }]}
            />
          </ChartCard>
          <ChartCard
            title="Are the scores honest?"
            takeaway="A score of 0.8 should be right about 80% of the time. Dots on the dashed diagonal are perfectly calibrated. Calibration is a step function, so scores take only a few distinct values."
            table={{ head: ["predicted", "observed", "pairs"], rows: rel.map((p) => [f4(p.predicted), f4(p.observed), int(p.pairs)]) }}
          >
            <LineChart
              label="Calibration: predicted match probability against observed match rate"
              xLabel="predicted probability"
              yLabel="observed rate"
              xDomain={[0, 1]}
              yDomain={[0, 1]}
              xFormat={(v) => v.toFixed(2)}
              yFormat={(v) => v.toFixed(2)}
              diagonal
              series={[{ name: "observed", color: COLORS.blue, dots: true, points: rel.map((p) => ({ x: p.predicted, y: p.observed })) }]}
            />
          </ChartCard>
          {wl && (
            <ChartCard
              title="What human review buys"
              takeaway={`${wl.pairs_in_band} pairs fall in the review band. A perfect reviewer resolving them lifts F1 from ${pct(wl.curve[0].f1)} to ${pct(wl.curve[wl.curve.length - 1].f1)}. Most of the gain comes from the first few.`}
              table={{ head: ["reviews", "precision", "recall", "F1"], rows: wl.curve.map((p) => [p.reviews, f4(p.precision), f4(p.recall), f4(p.f1)]) }}
            >
              <LineChart
                label="Pairwise F1 against the number of pairs a perfect reviewer resolves"
                xLabel="pairs reviewed"
                yLabel="F1"
                xDomain={[0, wl.curve[wl.curve.length - 1].reviews]}
                yDomain={pad(Math.min(...wlF1), Math.max(...wlF1), 0.3)}
                yFormat={(v) => v.toFixed(4)}
                series={[{ name: "F1", color: COLORS.blue, points: wl.curve.map((p) => ({ x: p.reviews, y: p.f1 })) }]}
              />
            </ChartCard>
          )}
        </div>
      )}
      <div className="grid gap-4 md:grid-cols-2">
        <ChartCard
          title="Blocking: how many true pairs each search finds"
          takeaway={`Blocking proposes ${int(r.blocking.candidate_pairs)} pairs instead of all of them and keeps ${pct(r.blocking.recall)} of the true pairs. No single search is enough; each later one exists to catch what the others miss. Hover a bar for the pairs only that search found.`}
          table={{ head: ["pass", "candidate pairs", "recall", "found only here"], rows: passes.map(([k, v]) => [PASS_NAME[k] ?? k, int(v.pairs), pct(v.recall), v.only_this_pass]) }}
        >
          <HBars format={(v) => pct(v, 1)} max={1} rows={passes.map(([k, v]) => ({ label: PASS_NAME[k] ?? k, value: v.recall, note: `${k}: ${int(v.pairs)} pairs, ${v.only_this_pass} true pairs found by no other pass` }))} />
        </ChartCard>
        {ea && (
          <ChartCard
            title="Why true pairs are missed"
            takeaway={`${ea.false_negative_pairs} of ${int(ea.true_pairs)} true pairs are missed. Most never reach the model: blocking did not propose them.`}
            table={{ head: ["cause", "pairs"], rows: Object.entries(ea.fn_by_cause) }}
          >
            <HBars color={COLORS.orange} rows={Object.entries(ea.fn_by_cause).map(([k, v]) => ({ label: titleCase(k), value: v }))} />
            <h4 className="mb-1 mt-4 text-sm font-medium text-ink-800">Wrong merges ({ea.false_positive_pairs} pairs)</h4>
            <HBars color={COLORS.aqua} rows={Object.entries(ea.fp_by_lookalike).map(([k, v]) => ({ label: titleCase(k), value: v }))} />
          </ChartCard>
        )}
      </div>
    </div>
  );
}

function RobustnessView({ rb }: { rb: Robustness }) {
  const rows: IntervalRow[] = rb.levels.map((l) => ({
    label: l.label,
    sub: `blocking recall ${pct(l.blocking_recall, 1)}`,
    items: [
      { series: "rules (E1)", color: COLORS.gray, value: l.E1 },
      { series: "shipped model", color: COLORS.blue, value: l.model, lo: l.model_ci[0], hi: l.model_ci[1] },
      ...(l.retrained != null && l.retrained_ci ? [{ series: "retrained on that data", color: COLORS.orange, value: l.retrained, lo: l.retrained_ci[0], hi: l.retrained_ci[1] }] : []),
    ],
  }));
  return (
    <div className="space-y-4">
      <ChartCard
        title="The same pipeline on noisier data"
        takeaway="Fresh datasets with more typos, missing values and look-alike people (twins, Jr/Sr, siblings). The shipped model degrades slowly, and retraining on the harder data barely helps, so it is not overfitted to one dataset. The loss is mostly in blocking recall."
        table={{
          head: ["data", "records", "blocking recall", "exact match", "rules", "shipped model", "retrained"],
          rows: rb.levels.map((l) => [l.label, int(l.records), pct(l.blocking_recall, 1), pct(l.E0, 1), pct(l.E1, 1), pct(l.model), l.retrained != null ? pct(l.retrained) : "–"]),
        }}
      >
        <IntervalChart rows={rows} domain={[0.86, 1]} format={(v) => pct(v, 1)} label="Pairwise F1 on datasets with increasing noise" />
      </ChartCard>
      <Card className="text-sm text-ink-600">
        Each dataset is generated with a different random seed, so none of its people appear in the training data. Intervals are 95% block-bootstrap.
        Reproduce with <code className="rounded bg-ink-100 px-1">python -m linkage robustness</code>.
      </Card>
    </div>
  );
}

const VARIANT_LABEL: Record<string, string> = {
  haiku_blind: "Haiku 5.5, records only",
  haiku_informed: "Haiku 5.5, also shown the model score",
  opus_blind: "Opus 5.5, records only",
  opus_informed: "Opus 5.5, also shown the model score",
};
const IMPACT_LABEL: Record<string, string> = {
  no_review: "No review (model only)",
  oracle_reviewer_whole_band: "Perfect human reviewer",
  haiku_blind_all_answers: "Haiku, every answer applied",
  haiku_informed_all_answers: "Haiku informed, every answer applied",
  opus_blind_all_answers: "Opus, every answer applied",
  opus_informed_all_answers: "Opus informed, every answer applied",
};

function AiView({ ex }: { ex: AiExperiment }) {
  const rows: IntervalRow[] = [
    { label: "Matching model alone", sub: `${ex.model_only.pairs} pairs, all answered`, items: [{ series: "accuracy", color: COLORS.gray, value: ex.model_only.accuracy_when_answered, lo: ex.model_only.accuracy_ci[0], hi: ex.model_only.accuracy_ci[1] }] },
    ...Object.entries(ex.variants).map(([k, v]) => ({
      label: VARIANT_LABEL[k] ?? k,
      sub: `answered ${v.answered} of ${v.pairs - v.errors}${v.errors ? ` (${v.errors} requests failed)` : ""}`,
      items: [{ series: "accuracy", color: k.startsWith("opus") ? COLORS.blue : COLORS.aqua, value: v.accuracy_when_answered, lo: v.accuracy_ci[0], hi: v.accuracy_ci[1] }],
    })),
  ];
  const impact = Object.entries(ex.f1_if_applied_automatically).filter(([k]) => IMPACT_LABEL[k]);
  const failed = Object.values(ex.variants).reduce((a, v) => a + v.errors, 0);
  return (
    <div className="space-y-4">
      <ChartCard
        title="Does a language-model second opinion help reviewers?"
        takeaway={`On the ${ex.pairs_in_band} pairs the model is unsure about (${ex.truly_same_in_band} are the same person), accuracy of each judge on the pairs it answered, with 95% intervals. Opus reading only the records beats the matching model by a wide margin; showing it the model's score did not help.`}
        table={{ head: ["judge", "pairs answered", "accuracy", "95% interval"], rows: [["Matching model alone", ex.model_only.pairs, pct(ex.model_only.accuracy_when_answered, 1), `${pct(ex.model_only.accuracy_ci[0], 1)} to ${pct(ex.model_only.accuracy_ci[1], 1)}`], ...Object.entries(ex.variants).map(([k, v]) => [VARIANT_LABEL[k] ?? k, v.answered, pct(v.accuracy_when_answered, 1), `${pct(v.accuracy_ci[0], 1)} to ${pct(v.accuracy_ci[1], 1)}`])] }}
      >
        <IntervalChart rows={rows} domain={[0.5, 1]} format={(v) => pct(v, 0)} label="Accuracy on uncertain pairs for the matching model and four copilot variants" legend={false} />
      </ChartCard>
      {failed > 0 && (
        <Notice tone="warn" title="Some copilot requests failed">
          {failed} requests failed ({Object.values(ex.variants).flatMap((v) => v.error_samples ?? [])[0] ?? "API error"}). Those rows cover only the pairs that completed. Re-run <code className="font-mono">python -m linkage assistant-eval</code> once the account has credit; finished requests are cached.
        </Notice>
      )}
      <ChartCard
        title="Why the copilot only advises"
        takeaway="If its verdicts were applied automatically, F1 would not improve and, for the cheaper model, would drop. The matching model already uses transitivity across whole clusters, which a single-pair judge cannot see. So the product keeps a human in the loop."
        table={{ head: ["applied automatically", "precision", "recall", "F1"], rows: impact.map(([k, v]) => [IMPACT_LABEL[k], f4(v.precision), f4(v.recall), f4(v.f1)]) }}
      >
        <IntervalChart
          label="Pairwise F1 if each judge's verdicts were applied automatically"
          legend={false}
          domain={[0.9965, 0.9992]}
          format={(v) => v.toFixed(4)}
          rows={impact.map(([k, v]) => ({
            label: IMPACT_LABEL[k],
            items: [{ series: "F1", color: k === "no_review" ? COLORS.gray : k.startsWith("oracle") ? COLORS.blue : k.startsWith("opus") ? COLORS.orange : COLORS.aqua, value: v.f1 }],
          }))}
        />
      </ChartCard>
      <Card className="text-sm text-ink-600">
        {ex.errors_by_region.true_pairs_scored_below_band} true pairs score below the review band and {ex.errors_by_region.false_pairs_scored_above_band} wrong
        pairs score above it, where no reviewer looks. Reviewing helps, but it cannot fix those.
      </Card>
    </div>
  );
}

export default function MetricsPage() {
  const [view, setView] = useState<View>("Overview");
  const q = useQuery({ queryKey: ["metrics"], queryFn: api.metrics });
  const stats = useQuery({ queryKey: ["stats"], queryFn: api.stats });
  const m = q.data;
  const loading = <div className="space-y-4"><Skeleton className="h-28 w-full" /><Skeleton className="h-64 w-full" /></div>;
  const none = (text: ReactNode) => <Card className="text-sm text-ink-600">{text}</Card>;
  return (
    <>
      <PageHeader title="Metrics" description="How the system is doing: what is in the database and how well the model finds the same person across sources. Figures come from the held-out development partition." />
      <div role="tablist" aria-label="Metric views" className="mb-5 inline-flex flex-wrap gap-1 rounded-xl bg-ink-100 p-1 text-sm">
        {VIEWS.map((v) => (
          <button
            key={v}
            role="tab"
            id={`tab-${v}`}
            aria-selected={view === v}
            aria-controls="metrics-panel"
            onClick={() => setView(v)}
            className={cn("rounded-lg px-3.5 py-1.5 font-medium transition-colors", view === v ? "bg-white text-ink-950 shadow-card" : "text-ink-700 hover:text-ink-950")}
          >
            {v}
          </button>
        ))}
      </div>
      <ErrorNote error={q.error ?? stats.error} className="mb-4" />
      <div role="tabpanel" id="metrics-panel" aria-labelledby={`tab-${view}`}>
        {view === "Overview" && (stats.data ? <Overview stats={stats.data} /> : loading)}
        {view === "Accuracy" &&
          (q.isLoading ? loading : m?.dev_report ? <Accuracy r={m.dev_report} /> : none(<>No evaluation report found. Run <code className="font-mono">python -m linkage evaluate --partition dev</code>.</>))}
        {view === "Robustness" &&
          (q.isLoading ? loading : m?.robustness ? <RobustnessView rb={m.robustness} /> : none(<>No robustness study found. Run <code className="font-mono">python -m linkage robustness</code>.</>))}
        {view === "AI copilot" &&
          (q.isLoading ? loading : m?.ai_experiment ? <AiView ex={m.ai_experiment} /> : none(<>No copilot experiment found. Run <code className="font-mono">python -m linkage assistant-eval</code> (needs a language-model key).</>))}
      </div>
    </>
  );
}
