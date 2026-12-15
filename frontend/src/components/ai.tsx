import { Sparkles } from "lucide-react";
import type { ReactNode } from "react";
import type { Suggestion } from "../api/client";
import { Badge, Button, type Tone } from "../ui";

const VERDICT: Record<Suggestion["verdict"], { label: string; tone: Tone }> = {
  same: { label: "the same person", tone: "ok" },
  different: { label: "different people", tone: "bad" },
  unsure: { label: "not sure", tone: "neutral" },
};

/** A language-model second opinion on a pair. It is advice: the reviewer's buttons are the only way to change a link. */
export function SuggestionCard({ s, onApply, applying, canApply = true }: { s: Suggestion; onApply?: () => void; applying?: boolean; canApply?: boolean }) {
  const v = VERDICT[s.verdict];
  return (
    <div className="rounded-xl border border-info-mid/25 bg-info-bg/60 p-4 text-sm" aria-label="AI second opinion">
      <div className="flex flex-wrap items-center gap-2">
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-info-fg">
          <Sparkles className="size-3.5" aria-hidden /> AI second opinion
        </span>
        <Badge tone={v.tone}>{v.label}</Badge>
        <span className="text-xs text-ink-700">{s.confidence} confidence</span>
        {s.cached && <span className="text-xs text-ink-600">saved earlier</span>}
        {s.llm_model && <span className="ml-auto text-xs text-ink-600">{s.llm_model}</span>}
      </div>
      <p className="mt-2 text-ink-900">{s.rationale}</p>
      {s.evidence_for?.length || s.evidence_against?.length ? (
        <div className="mt-3 grid gap-3 text-xs sm:grid-cols-2">
          <List title="Points to the same person" items={s.evidence_for ?? []} mark="+" />
          <List title="Points to different people" items={s.evidence_against ?? []} mark="−" />
        </div>
      ) : null}
      {s.check_next && (
        <p className="mt-3 text-xs text-ink-800">
          <span className="font-semibold">To settle it:</span> {s.check_next}
        </p>
      )}
      <div className="mt-3 flex items-center justify-between gap-2">
        <span className="text-xs text-ink-600">Advice only. Nothing changes until a person decides.</span>
        {onApply && s.verdict !== "unsure" && canApply && (
          <Button variant="secondary" size="sm" loading={applying} onClick={onApply}>
            Accept: {v.label}
          </Button>
        )}
      </div>
    </div>
  );
}

function List({ title, items, mark }: { title: string; items: string[]; mark: string }) {
  if (!items.length) return <div />;
  return (
    <div>
      <div className="mb-1 font-semibold text-ink-800">{title}</div>
      <ul className="space-y-0.5 text-ink-800">
        {items.map((t, i) => (
          <li key={i}>
            {mark} {t}
          </li>
        ))}
      </ul>
    </div>
  );
}

function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**")) return <strong key={i}>{part.slice(2, -2)}</strong>;
    if (part.startsWith("`") && part.endsWith("`")) return <code key={i} className="rounded bg-subtle px-1 font-mono text-[0.88em] text-ink-900">{part.slice(1, -1)}</code>;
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
          {list.items.map((it, i) => (
            <li key={i}>{inline(it)}</li>
          ))}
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
