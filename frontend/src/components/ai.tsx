import type { ReactNode } from "react";
import type { Suggestion } from "../api/client";

const VERDICT = {
  same: { label: "the same person", chip: "bg-emerald-100 text-emerald-900 ring-emerald-300" },
  different: { label: "different people", chip: "bg-rose-100 text-rose-900 ring-rose-300" },
  unsure: { label: "not sure", chip: "bg-slate-100 text-slate-800 ring-slate-300" },
} as const;

/** A language-model second opinion on a pair. It is advice: the reviewer's buttons are the only way to change a link. */
export function SuggestionCard({ s, onApply, applying }: { s: Suggestion; onApply?: () => void; applying?: boolean }) {
  const v = VERDICT[s.verdict];
  return (
    <div className="rounded-md border border-indigo-200 bg-indigo-50/60 p-3 text-sm" aria-label="AI second opinion">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-semibold uppercase tracking-wide text-indigo-800">AI second opinion</span>
        <span className={`rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${v.chip}`}>{v.label}</span>
        <span className="text-xs text-slate-600">{s.confidence} confidence</span>
        {s.cached && <span className="text-xs text-slate-500">saved earlier</span>}
        {s.llm_model && <span className="ml-auto text-xs text-slate-500">{s.llm_model}</span>}
      </div>
      <p className="mt-1.5 text-slate-800">{s.rationale}</p>
      {(s.evidence_for?.length || s.evidence_against?.length) ? (
        <div className="mt-2 grid gap-2 text-xs sm:grid-cols-2">
          <List title="Points to the same person" items={s.evidence_for ?? []} mark="+" />
          <List title="Points to different people" items={s.evidence_against ?? []} mark="−" />
        </div>
      ) : null}
      {s.check_next && <p className="mt-2 text-xs text-slate-700"><span className="font-medium">To settle it:</span> {s.check_next}</p>}
      <div className="mt-2 flex items-center justify-between gap-2">
        <span className="text-xs text-slate-500">Advice only. Nothing changes until you decide.</span>
        {onApply && s.verdict !== "unsure" && (
          <button className="rounded border border-indigo-300 bg-white px-2 py-1 text-xs font-medium text-indigo-900 hover:bg-indigo-50" disabled={applying} onClick={onApply}>
            Accept: {v.label}
          </button>
        )}
      </div>
    </div>
  );
}

function List({ title, items, mark }: { title: string; items: string[]; mark: string }) {
  if (!items.length) return <div />;
  return (
    <div>
      <div className="mb-0.5 font-medium text-slate-700">{title}</div>
      <ul className="space-y-0.5 text-slate-700">
        {items.map((t, i) => (
          <li key={i}>{mark} {t}</li>
        ))}
      </ul>
    </div>
  );
}

function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**")) return <strong key={i}>{part.slice(2, -2)}</strong>;
    if (part.startsWith("`") && part.endsWith("`")) return <code key={i} className="rounded bg-slate-100 px-1 text-[0.9em]">{part.slice(1, -1)}</code>;
    return part;
  });
}

/** Just enough Markdown for chat answers: paragraphs, bullet and numbered lists, bold, inline code. No raw HTML. */
export function Markdown({ text }: { text: string }) {
  const blocks: ReactNode[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;
  let para: string[] = [];
  const flushPara = () => {
    if (para.length) blocks.push(<p key={blocks.length}>{inline(para.join(" "))}</p>);
    para = [];
  };
  const flushList = () => {
    if (list) {
      const Tag = list.ordered ? "ol" : "ul";
      blocks.push(
        <Tag key={blocks.length} className={`ml-5 space-y-0.5 ${list.ordered ? "list-decimal" : "list-disc"}`}>
          {list.items.map((it, i) => <li key={i}>{inline(it)}</li>)}
        </Tag>,
      );
    }
    list = null;
  };
  for (const line of text.split("\n")) {
    const bullet = /^\s*[-*]\s+(.*)$/.exec(line);
    const numbered = /^\s*\d+[.)]\s+(.*)$/.exec(line);
    if (bullet || numbered) {
      flushPara();
      const ordered = !!numbered;
      if (list && list.ordered !== ordered) flushList();
      list = list ?? { ordered, items: [] };
      list.items.push((bullet ?? numbered)![1]);
    } else if (line.trim() === "") {
      flushPara();
      flushList();
    } else {
      flushList();
      para.push(line.trim());
    }
  }
  flushPara();
  flushList();
  return <div className="space-y-2">{blocks}</div>;
}
