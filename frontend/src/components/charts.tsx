import { useId, useState, type ReactNode } from "react";
import { Card } from "../ui";

/**
 * Categorical chart colours (blue, orange, teal), checked with the dataviz validator: lightness band, chroma floor, colour-blind
 * separation and 3:1 against white all pass. `gray` and `ink` are neutrals for baselines and annotations. They mirror the
 * `--color-chart-*` tokens in index.css; `src/styles/tokens.test.ts` fails if the two drift apart.
 */
export const COLORS = { blue: "#2f6bd1", orange: "#c2570c", aqua: "#088f83", gold: "#8a6f00", violet: "#6b4fd8", gray: "#6c8a9b", ink: "#2b4e63" };

const GRID = "#d3e0e7";
const AXIS_TEXT = "#40657a";

/** Round tick values (0.2, 0.4, … or 50, 100, …) inside [lo, hi], about n of them. */
function ticks(lo: number, hi: number, n = 5): number[] {
  const raw = (hi - lo) / (n - 1) || 1;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const norm = raw / mag;
  const step = (norm < 1.5 ? 1 : norm < 3 ? 2 : norm < 7 ? 5 : 10) * mag;
  const out: number[] = [];
  for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + step * 1e-9; v += step) out.push(Number(v.toFixed(10)));
  return out;
}

type Tip = { x: number; y: number; content: ReactNode } | null;

function TipBox({ tip, w, h }: { tip: Tip; w: number; h: number }) {
  if (!tip) return null;
  const flip = tip.x / w > 0.62;
  return (
    <div
      role="tooltip"
      className="pointer-events-none absolute z-10 rounded-md border border-line bg-white px-2.5 py-1.5 text-xs shadow-md"
      style={{
        left: `${(tip.x / w) * 100}%`,
        top: `${(tip.y / h) * 100}%`,
        transform: `translate(${flip ? "calc(-100% - 10px)" : "10px"}, -50%)`,
        whiteSpace: "nowrap",
      }}
    >
      {tip.content}
    </div>
  );
}

export function Legend({ items }: { items: { name: string; color: string; dashed?: boolean }[] }) {
  if (items.length < 2) return null;
  return (
    <ul className="mb-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-700" aria-label="Legend">
      {items.map((it) => (
        <li key={it.name} className="flex items-center gap-1.5">
          <svg width="18" height="8" aria-hidden>
            <line x1="0" y1="4" x2="18" y2="4" stroke={it.color} strokeWidth="2.5" strokeLinecap="round" strokeDasharray={it.dashed ? "4 3" : undefined} />
          </svg>
          {it.name}
        </li>
      ))}
    </ul>
  );
}

/** A figure with a title, one sentence saying what to take from it, the chart, and the same data as a table. */
export function ChartCard({
  title,
  takeaway,
  children,
  table,
  className = "",
}: {
  title: string;
  takeaway?: ReactNode;
  children: ReactNode;
  table?: { head: string[]; rows: (string | number)[][] };
  className?: string;
}) {
  return (
    <Card className={className}>
      <h3 className="font-medium text-ink-900">{title}</h3>
      {takeaway && <p className="mb-2 mt-0.5 text-sm text-ink-600">{takeaway}</p>}
      {children}
      {table && (
        <details className="mt-2 text-xs text-ink-600">
          <summary className="cursor-pointer select-none text-ink-600">Show as a table</summary>
          <div className="mt-1 max-h-56 overflow-auto">
            <table className="w-full border-collapse">
              <thead>
                <tr className="text-left text-ink-600">
                  {table.head.map((h) => (
                    <th key={h} className="py-0.5 pr-3 font-medium">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {table.rows.map((r, i) => (
                  <tr key={i} className="border-t border-ink-100">
                    {r.map((c, j) => (
                      <td key={j} className="py-0.5 pr-3 tabular-nums">{c}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </Card>
  );
}

export type Series = { name: string; color: string; points: { x: number; y: number }[]; dashed?: boolean; dots?: boolean };

/** Lines on one shared axis, a crosshair with a tooltip on hover, and optional dashed vertical markers. */
export function LineChart({
  series,
  xDomain,
  yDomain,
  xLabel,
  yLabel,
  xFormat = (v) => String(v),
  yFormat = (v) => String(v),
  markers = [],
  diagonal = false,
  height = 230,
  label,
}: {
  series: Series[];
  xDomain: [number, number];
  yDomain: [number, number];
  xLabel: string;
  yLabel: string;
  xFormat?: (v: number) => string;
  yFormat?: (v: number) => string;
  markers?: { x: number; label: string }[];
  diagonal?: boolean;
  height?: number;
  label: string;
}) {
  const W = 560;
  const H = height;
  const m = { l: 56, r: 16, t: 12, b: 42 };
  const [x0, x1] = xDomain;
  const [y0, y1] = yDomain;
  const sx = (v: number) => m.l + ((v - x0) / (x1 - x0 || 1)) * (W - m.l - m.r);
  const sy = (v: number) => H - m.b - ((v - y0) / (y1 - y0 || 1)) * (H - m.t - m.b);
  const [hover, setHover] = useState<number | null>(null); // x value of the hovered position
  const clip = useId();

  const near = (s: Series, x: number) => s.points.reduce((best, p) => (Math.abs(p.x - x) < Math.abs(best.x - x) ? p : best), s.points[0]);
  const onMove = (e: React.MouseEvent<SVGRectElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const vx = ((e.clientX - box.left) / box.width) * (W - m.l - m.r) + m.l;
    setHover(x0 + ((vx - m.l) / (W - m.l - m.r)) * (x1 - x0));
  };
  const hits = hover == null ? [] : series.filter((s) => s.points.length).map((s) => ({ s, p: near(s, hover) }));
  const anchor = hits[0]?.p;

  return (
    <div>
      <Legend items={series} />
      <div className="relative">
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={label}>
          <defs>
            <clipPath id={clip}>
              <rect x={m.l} y={m.t} width={W - m.l - m.r} height={H - m.t - m.b} />
            </clipPath>
          </defs>
          {ticks(y0, y1).map((v) => (
            <g key={`y${v}`}>
              <line x1={m.l} x2={W - m.r} y1={sy(v)} y2={sy(v)} stroke={GRID} strokeWidth="1" />
              <text x={m.l - 6} y={sy(v) + 4} textAnchor="end" fontSize="11" fill={AXIS_TEXT}>{yFormat(v)}</text>
            </g>
          ))}
          {ticks(x0, x1).map((v) => (
            <text key={`x${v}`} x={sx(v)} y={H - m.b + 15} textAnchor="middle" fontSize="11" fill={AXIS_TEXT}>{xFormat(v)}</text>
          ))}
          <text x={(m.l + W - m.r) / 2} y={H - 4} textAnchor="middle" fontSize="11" fill={AXIS_TEXT}>{xLabel}</text>
          <text transform={`translate(12 ${(m.t + H - m.b) / 2}) rotate(-90)`} textAnchor="middle" fontSize="11" fill={AXIS_TEXT}>{yLabel}</text>
          {diagonal && <line x1={sx(Math.max(x0, y0))} y1={sy(Math.max(x0, y0))} x2={sx(Math.min(x1, y1))} y2={sy(Math.min(x1, y1))} stroke={COLORS.gray} strokeDasharray="4 4" />}
          {markers.map((mk) => (
            <g key={mk.label}>
              <line x1={sx(mk.x)} x2={sx(mk.x)} y1={m.t} y2={H - m.b} stroke={COLORS.ink} strokeDasharray="4 3" strokeWidth="1" />
              <text x={sx(mk.x) + 4} y={m.t + 10} fontSize="11" fill={COLORS.ink} stroke="#fff" strokeWidth="3" paintOrder="stroke">{mk.label}</text>
            </g>
          ))}
          <g clipPath={`url(#${clip})`}>
            {series.filter((s) => !s.dots).map((s) => (
              <path
                key={s.name}
                d={s.points.map((p, i) => `${i ? "L" : "M"}${sx(p.x).toFixed(1)} ${sy(p.y).toFixed(1)}`).join("")}
                fill="none"
                stroke={s.color}
                strokeWidth="2"
                strokeLinejoin="round"
                strokeLinecap="round"
                strokeDasharray={s.dashed ? "5 4" : undefined}
              />
            ))}
          </g>
          {series.filter((s) => s.dots).map((s) =>
            s.points.map((p, i) => <circle key={`${s.name}${i}`} cx={sx(p.x)} cy={sy(p.y)} r="4.5" fill={s.color} stroke="#fff" strokeWidth="2" />),
          )}
          {anchor && <line x1={sx(anchor.x)} x2={sx(anchor.x)} y1={m.t} y2={H - m.b} stroke={COLORS.gray} strokeWidth="1" />}
          {hits.map(({ s, p }) => (
            <circle key={s.name} cx={sx(p.x)} cy={sy(p.y)} r="4" fill={s.color} stroke="#fff" strokeWidth="2" />
          ))}
          <rect x={m.l} y={m.t} width={W - m.l - m.r} height={H - m.t - m.b} fill="transparent" onMouseMove={onMove} onMouseLeave={() => setHover(null)} />
        </svg>
        <TipBox
          w={W}
          h={H}
          tip={
            anchor
              ? {
                  x: sx(anchor.x),
                  y: m.t + 28,
                  content: (
                    <div>
                      <div className="mb-0.5 font-medium text-ink-900">{xLabel}: {xFormat(anchor.x)}</div>
                      {hits.map(({ s, p }) => (
                        <div key={s.name} className="flex items-center gap-1.5 text-ink-700">
                          <span className="inline-block h-2 w-2 rounded-full" style={{ background: s.color }} />
                          {s.name}: <span className="tabular-nums">{yFormat(p.y)}</span>
                        </div>
                      ))}
                    </div>
                  ),
                }
              : null
          }
        />
      </div>
    </div>
  );
}

export type IntervalRow = {
  label: string;
  sub?: string;
  items: { series: string; color: string; value: number; lo?: number; hi?: number }[];
};

/** One dot per value with a whisker for its 95% interval, rows on a shared horizontal axis. */
export function IntervalChart({
  rows,
  domain,
  format,
  label,
  legend = true,
}: {
  rows: IntervalRow[];
  domain: [number, number];
  format: (v: number) => string;
  label: string;
  legend?: boolean;
}) {
  const W = 760;
  const labelW = 270;
  const rowH = rows.some((r) => r.items.length > 1) ? 46 : 34;
  const H = rows.length * rowH + 34;
  const [d0, d1] = domain;
  const sx = (v: number) => labelW + ((Math.min(Math.max(v, d0), d1) - d0) / (d1 - d0)) * (W - labelW - 78);
  const [hover, setHover] = useState<number | null>(null);
  const seen = new Map<string, string>();
  rows.forEach((r) => r.items.forEach((i) => seen.set(i.series, i.color)));
  const row = hover != null ? rows[hover] : null;

  return (
    <div className="max-w-3xl">
      {legend && <Legend items={[...seen].map(([name, color]) => ({ name, color }))} />}
      <div className="relative">
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={label}>
          {ticks(d0, d1).map((v) => (
            <g key={v}>
              <line x1={sx(v)} x2={sx(v)} y1={0} y2={rows.length * rowH} stroke={GRID} strokeWidth="1" />
              <text x={sx(v)} y={rows.length * rowH + 16} textAnchor="middle" fontSize="11" fill={AXIS_TEXT}>{format(v)}</text>
            </g>
          ))}
          {rows.map((r, i) => (
            <g key={r.label} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
              <rect x={0} y={i * rowH} width={W} height={rowH} fill={hover === i ? "#eaf1f4" : "transparent"} />
              <text x={0} y={i * rowH + rowH / 2 + (r.sub ? -2 : 4)} fontSize="12" fill="#10283a">{r.label}</text>
              {r.sub && <text x={0} y={i * rowH + rowH / 2 + 12} fontSize="10.5" fill={AXIS_TEXT}>{r.sub}</text>}
              {r.items.map((it, k) => {
                const cy = i * rowH + (r.items.length === 1 ? rowH / 2 : rowH / 2 + (k - (r.items.length - 1) / 2) * 15);
                return (
                  <g key={it.series}>
                    {it.lo != null && it.hi != null && (
                      <line x1={sx(it.lo)} x2={sx(it.hi)} y1={cy} y2={cy} stroke={it.color} strokeWidth="2" strokeLinecap="round" opacity="0.55" />
                    )}
                    <circle cx={sx(it.value)} cy={cy} r="4.5" fill={it.color} stroke="#fff" strokeWidth="2" />
                    <text x={sx(it.hi ?? it.value) + 9} y={cy + 4} fontSize="11" fill="#10283a" className="tabular-nums">{format(it.value)}</text>
                  </g>
                );
              })}
            </g>
          ))}
        </svg>
        <TipBox
          w={W}
          h={H}
          tip={
            row
              ? {
                  x: W * 0.5,
                  y: hover! * rowH + rowH / 2,
                  content: (
                    <div>
                      <div className="mb-0.5 font-medium text-ink-900">{row.label}</div>
                      {row.items.map((it) => (
                        <div key={it.series} className="flex items-center gap-1.5 text-ink-700">
                          <span className="inline-block h-2 w-2 rounded-full" style={{ background: it.color }} />
                          {it.series}: <span className="tabular-nums">{format(it.value)}</span>
                          {it.lo != null && it.hi != null && <span className="text-ink-600 tabular-nums">[{format(it.lo)}, {format(it.hi)}]</span>}
                        </div>
                      ))}
                    </div>
                  ),
                }
              : null
          }
        />
      </div>
    </div>
  );
}

/** Horizontal bars in HTML: label, bar, value. Bars start at zero and are rounded only at the data end. */
export function HBars({
  rows,
  format = (v) => v.toLocaleString("en-US"),
  color = COLORS.blue,
  max,
}: {
  rows: { label: string; value: number; note?: string }[];
  format?: (v: number) => string;
  color?: string;
  max?: number;
}) {
  const top = max ?? Math.max(...rows.map((r) => r.value), 1);
  return (
    <ul className="space-y-1.5 text-sm">
      {rows.map((r) => (
        <li key={r.label} className="grid grid-cols-[minmax(8rem,14rem)_1fr_auto] items-center gap-3" title={r.note ?? `${r.label}: ${format(r.value)}`}>
          <span className="leading-tight text-ink-700">{r.label}</span>
          <span className="h-3 rounded-r-[4px] bg-ink-100">
            <span className="block h-3 rounded-r-[4px]" style={{ width: `${Math.max(1, (r.value / top) * 100)}%`, background: color }} />
          </span>
          <span className="w-16 text-right tabular-nums text-ink-800">{format(r.value)}</span>
        </li>
      ))}
    </ul>
  );
}

export function Kpi({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) {
  return (
    <div className="rounded-xl border border-line bg-white p-4 shadow-card">
      <div className="text-xs uppercase tracking-wide text-ink-600">{label}</div>
      <div className="mt-0.5 text-2xl font-semibold tabular-nums text-ink-900">{value}</div>
      {sub && <div className="text-xs text-ink-600">{sub}</div>}
    </div>
  );
}

/**
 * A cell shaded on one teal ramp, light to dark. The ramp skips the middle tones on purpose: dark text needs a light cell and
 * white text a dark one, and in the middle neither reaches 4.5:1. `charts.test.tsx` checks every value from 0 to 100.
 */
const RAMP = {
  light: { from: [238, 249, 248], to: [116, 204, 195] }, // brand-50 to brand-300, with dark text
  dark: { from: [14, 98, 92], to: [11, 63, 60] }, // brand-700 to brand-900, with white text
};
const mix = (a: number[], b: number[], t: number) => a.map((c, i) => Math.round(c + (b[i] - c) * t));

export function heat(value: number): { background: string; color: string } {
  const t = Math.min(Math.max(value / 100, 0), 1);
  const dark = t > 0.5;
  const ramp = dark ? RAMP.dark : RAMP.light;
  const rgb = mix(ramp.from, ramp.to, dark ? (t - 0.5) * 2 : t * 2);
  return { background: `rgb(${rgb.join(",")})`, color: dark ? "#ffffff" : "#0a1d27" };
}
