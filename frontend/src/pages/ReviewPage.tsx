import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Schemas, type Suggestion } from "../api/client";
import { SuggestionCard } from "../components/ai";
import { Card, CompareTable, ErrorNote, Reasons } from "../components/ui";

const PAGE = 5;
type Verdict = Schemas["DecisionIn"]["verdict"];
type Item = Schemas["ReviewItem"];
const keyOf = (it: Item) => `${it.record_a.record_id}-${it.record_b.record_id}`;
const VERDICT_TEXT: Record<Verdict, string> = { same: "same person", different: "different people", unsure: "unsure" };


/** Why the linker queued a pair even though its score may be outside the uncertain band (set by the incremental linker). */
const REASONS: Record<string, { label: string; detail: string }> = {
  ambiguous_bridge: { label: "between two entities", detail: "A new record matched two different entities almost equally well, so it was given its own entity and queued." },
  entity_bridge: { label: "joins two entities", detail: "A new record was attached to one entity but also matches another strongly; a person should decide whether they are the same." },
  sparse_record: { label: "only a name", detail: "A new record with no date of birth, phone, member number or address matched an existing patient by name; a name alone is never linked automatically." },
  score_in_review_band: { label: "plausible but below the link threshold", detail: "A new record was close to an existing entity but not close enough to join it." },
};

function PairCard({
  item,
  focused,
  index,
  note,
  setNote,
  suggestion,
  aiEnabled,
  asking,
  askError,
  busy,
  onAsk,
  onDecide,
  onOpenEntity,
  onFocus,
}: {
  item: Item;
  focused: boolean;
  index: number;
  note: string;
  setNote: (s: string) => void;
  suggestion: Suggestion | undefined;
  aiEnabled: boolean;
  asking: boolean;
  askError: string | null;
  busy: boolean;
  onAsk: (refresh: boolean) => void;
  onDecide: (v: Verdict, note: string) => void;
  onOpenEntity: (id: number) => void;
  onFocus: () => void;
}) {
  const { record_a: a, record_b: b } = item;
  return (
    <div id={`pair-${index}`} onClick={onFocus} className={`rounded-lg ${focused ? "ring-2 ring-blue-500 ring-offset-2" : ""}`}>
      <Card>
        <div className="mb-3 flex flex-wrap items-center gap-3 text-sm">
          <span className="rounded bg-slate-100 px-1.5 text-xs text-slate-600">{index + 1}</span>
          <span className="font-medium">Model score {item.score.toFixed(3)}</span>
          <span className="text-slate-600">{item.same_entity ? "currently in the same entity" : "currently in different entities"}</span>
          {item.review_reason && REASONS[item.review_reason] && (
            <span title={REASONS[item.review_reason].detail} className="rounded border border-amber-300 bg-amber-50 px-1.5 text-xs text-amber-900">
              Flagged: {REASONS[item.review_reason].label}
            </span>
          )}
          {a.entity_id != null && (
            <button className="text-blue-700 underline" onClick={() => onOpenEntity(a.entity_id!)}>entity {a.entity_id}</button>
          )}
          {b.entity_id != null && b.entity_id !== a.entity_id && (
            <button className="text-blue-700 underline" onClick={() => onOpenEntity(b.entity_id!)}>entity {b.entity_id}</button>
          )}
        </div>
        <div className="grid gap-5 md:grid-cols-2">
          <CompareTable a={a} b={b} />
          <div>
            <h4 className="mb-2 text-sm font-medium">Why the model is unsure</h4>
            <Reasons reasons={item.reasons} />
          </div>
        </div>
        <div className="mt-3">
          {suggestion ? (
            <div className="space-y-1">
              <SuggestionCard s={suggestion} applying={busy} onApply={() => onDecide(suggestion.verdict, `AI-assisted (${suggestion.llm_model ?? "assistant"}, ${suggestion.confidence} confidence): ${suggestion.rationale}`)} />
              <button className="text-xs text-slate-500 underline" disabled={asking || !aiEnabled} onClick={() => onAsk(true)}>
                {asking ? "Asking again…" : "Ask again"}
              </button>
            </div>
          ) : (
            <button
              className="rounded border border-indigo-300 bg-indigo-50 px-3 py-1.5 text-sm font-medium text-indigo-900 hover:bg-indigo-100"
              disabled={asking || !aiEnabled}
              title={aiEnabled ? "Ask the language model for a second opinion (a)" : "AI assistance is off: set ANTHROPIC_API_KEY on the server"}
              onClick={() => onAsk(false)}
            >
              {asking ? "Thinking…" : "Ask AI for a second opinion"}
            </button>
          )}
          {askError && <p role="alert" className="mt-1 text-sm text-red-800">{askError}</p>}
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
          <input
            className="min-w-48 flex-1 rounded border border-slate-300 px-2 py-1 text-sm"
            placeholder="note (optional)"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            aria-label="Note"
          />
          <button className="rounded bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white" disabled={busy} onClick={() => onDecide("same", note)}>
            Same person <kbd className="ml-1 rounded bg-emerald-700 px-1 text-[10px]">S</kbd>
          </button>
          <button className="rounded bg-rose-600 px-3 py-1.5 text-sm font-medium text-white" disabled={busy} onClick={() => onDecide("different", note)}>
            Different people <kbd className="ml-1 rounded bg-rose-700 px-1 text-[10px]">D</kbd>
          </button>
          <button className="rounded border border-slate-300 px-3 py-1.5 text-sm" disabled={busy} onClick={() => onDecide("unsure", note)}>
            Unsure <kbd className="ml-1 rounded bg-slate-100 px-1 text-[10px]">U</kbd>
          </button>
        </div>
      </Card>
    </div>
  );
}

type Filter = "all" | "disagree" | "unsure";

export default function ReviewPage({ onOpenEntity }: { onOpenEntity: (id: number) => void }) {
  const qc = useQueryClient();
  const [offset, setOffset] = useState(0);
  const [reviewer, setReviewer] = useState(() => localStorage.getItem("reviewer") || "reviewer");
  const [focus, setFocus] = useState(0);
  const [filter, setFilter] = useState<Filter>("all");
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [sugs, setSugs] = useState<Record<string, Suggestion>>({});
  const [asking, setAsking] = useState<Record<string, boolean>>({});
  const [askErr, setAskErr] = useState<Record<string, string>>({});
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const queue = useQuery({ queryKey: ["queue", offset], queryFn: () => api.queue(PAGE, offset) });
  const status = useQuery({ queryKey: ["assistant-status"], queryFn: api.assistantStatus, staleTime: 60_000 });
  const version = useQuery({ queryKey: ["version"], queryFn: api.version });
  const aiEnabled = status.data?.enabled ?? false;
  const tLink = version.data?.thresholds?.t_link ?? 0.5;
  const items = queue.data?.items ?? [];

  const sugFor = (it: Item): Suggestion | undefined => sugs[keyOf(it)] ?? it.suggestion ?? undefined;
  const shown = items.filter((it) => {
    const s = sugFor(it);
    if (filter === "all") return true;
    if (!s) return false;
    if (filter === "unsure") return s.verdict === "unsure";
    return s.verdict !== "unsure" && (s.verdict === "same") !== it.score >= tLink;
  });

  useEffect(() => {
    localStorage.setItem("reviewer", reviewer);
  }, [reviewer]);
  useEffect(() => {
    setFocus(0);
  }, [offset, filter]);

  const decide = useMutation({
    mutationFn: ({ item, verdict, note }: { item: Item; verdict: Verdict; note: string }) =>
      api.decide({ record_a: item.record_a.record_id, record_b: item.record_b.record_id, verdict, reviewer, note: note.trim() || null }),
    onSuccess: (_d, v) => {
      setToast(`Saved: records ${v.item.record_a.record_id} and ${v.item.record_b.record_id} marked ${VERDICT_TEXT[v.verdict]}.`);
      qc.invalidateQueries({ queryKey: ["queue"] });
      qc.invalidateQueries({ queryKey: ["stats"] });
    },
  });
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 4000);
    return () => clearTimeout(t);
  }, [toast]);

  const ask = useCallback(
    async (it: Item, refresh: boolean) => {
      const k = keyOf(it);
      setAsking((m) => ({ ...m, [k]: true }));
      setAskErr((m) => ({ ...m, [k]: "" }));
      try {
        const s = await api.suggest(it.record_a.record_id, it.record_b.record_id, refresh);
        setSugs((m) => ({ ...m, [k]: s }));
      } catch (e) {
        setAskErr((m) => ({ ...m, [k]: e instanceof Error ? e.message : String(e) }));
      } finally {
        setAsking((m) => ({ ...m, [k]: false }));
      }
    },
    [],
  );

  const prescreen = async () => {
    const todo = items.filter((it) => !sugFor(it));
    setProgress({ done: 0, total: todo.length });
    let next = 0;
    const worker = async () => {
      while (next < todo.length) {
        const it = todo[next++];
        await ask(it, false);
        setProgress((p) => (p ? { ...p, done: p.done + 1 } : p));
      }
    };
    await Promise.all([worker(), worker(), worker()]);
    setProgress(null);
  };

  // keyboard: j/k move, s/d/u decide, a asks the AI. Ignored while typing in a field.
  const latest = useRef({ shown, focus });
  latest.current = { shown, focus };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || e.metaKey || e.ctrlKey || e.altKey) return;
      const { shown: list, focus: f } = latest.current;
      const it = list[f];
      if (e.key === "j") setFocus((x) => Math.min(list.length - 1, x + 1));
      else if (e.key === "k") setFocus((x) => Math.max(0, x - 1));
      else if (it && ["s", "d", "u"].includes(e.key) && !decide.isPending)
        decide.mutate({ item: it, verdict: e.key === "s" ? "same" : e.key === "d" ? "different" : "unsure", note: notes[keyOf(it)] ?? "" });
      else if (it && e.key === "a" && aiEnabled) ask(it, false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });
  useEffect(() => {
    document.getElementById(`pair-${focus}`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [focus]);

  const chip = (f: Filter, label: string) => (
    <button
      key={f}
      onClick={() => setFilter(f)}
      aria-pressed={filter === f}
      className={`rounded-full border px-2.5 py-0.5 text-xs ${filter === f ? "border-blue-600 bg-blue-50 text-blue-800" : "border-slate-300 text-slate-700 hover:bg-slate-50"}`}
    >
      {label}
    </button>
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          {queue.data ? `${queue.data.total.toLocaleString("en-US")} undecided pairs, most uncertain first.` : "Loading the queue…"} A decision merges or splits the
          entities straight away and is kept in the history.
        </p>
        <label className="text-sm">
          <span className="mr-2 text-slate-600">Reviewer</span>
          <input className="rounded border border-slate-300 px-2 py-1" value={reviewer} onChange={(e) => setReviewer(e.target.value || "reviewer")} />
        </label>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <button
          className="rounded border border-indigo-300 bg-indigo-50 px-3 py-1 text-sm font-medium text-indigo-900 hover:bg-indigo-100"
          disabled={!aiEnabled || !!progress || items.every((it) => sugFor(it))}
          title={aiEnabled ? "Get an AI second opinion on every pair on this page" : "AI assistance is off: set ANTHROPIC_API_KEY on the server"}
          onClick={prescreen}
        >
          {progress ? `Asking AI… ${progress.done}/${progress.total}` : "Pre-screen this page with AI"}
        </button>
        <span className="text-xs text-slate-500">Show:</span>
        {chip("all", "all pairs")}
        {chip("disagree", "AI disagrees with the model")}
        {chip("unsure", "AI is unsure")}
        <span className="ml-auto hidden text-xs text-slate-500 md:inline">keys: J / K move · S same · D different · U unsure · A ask AI</span>
      </div>
      {!status.isLoading && !aiEnabled && (
        <p className="rounded border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-600">
          AI second opinions are off because no API key is configured. Reviewing works the same without them.
        </p>
      )}
      <ErrorNote error={queue.error ?? decide.error} />
      {queue.data && items.length === 0 && <Card>Nothing left to review.</Card>}
      {items.length > 0 && shown.length === 0 && <Card className="text-sm text-slate-600">No pair on this page matches that filter. Pre-screen the page first, or choose “all pairs”.</Card>}
      {shown.map((it, i) => (
        <PairCard
          key={keyOf(it)}
          item={it}
          index={i}
          focused={i === focus}
          note={notes[keyOf(it)] ?? ""}
          setNote={(s) => setNotes((m) => ({ ...m, [keyOf(it)]: s }))}
          suggestion={sugFor(it)}
          aiEnabled={aiEnabled}
          asking={!!asking[keyOf(it)]}
          askError={askErr[keyOf(it)] || null}
          busy={decide.isPending}
          onAsk={(r) => ask(it, r)}
          onDecide={(v, n) => decide.mutate({ item: it, verdict: v, note: n })}
          onOpenEntity={onOpenEntity}
          onFocus={() => setFocus(i)}
        />
      ))}
      <div className="flex gap-2">
        <button className="rounded border border-slate-300 px-3 py-1 text-sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
          Previous
        </button>
        <button className="rounded border border-slate-300 px-3 py-1 text-sm" disabled={!queue.data || offset + PAGE >= queue.data.total} onClick={() => setOffset(offset + PAGE)}>
          Next
        </button>
      </div>
      {toast && (
        <div role="status" className="fixed bottom-4 right-4 z-20 rounded-md bg-slate-900 px-4 py-2 text-sm text-white shadow-lg">
          {toast}
        </div>
      )}
    </div>
  );
}
