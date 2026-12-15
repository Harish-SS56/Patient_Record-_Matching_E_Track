import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, ChevronLeft, ChevronRight, CircleHelp, ClipboardCheck, Sparkles, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Schemas, type Suggestion } from "../api/client";
import { useAuth } from "../app/auth";
import { SuggestionCard } from "../components/ai";
import { CompareTable, Reasons } from "../components/record";
import { cn } from "../lib/cn";
import { Badge, Button, Card, EmptyState, ErrorNote, Input, Kbd, Notice, PageHeader, Skeleton, toast, Tooltip } from "../ui";

const PAGE = 5;
type Verdict = Schemas["DecisionIn"]["verdict"];
type Item = Schemas["ReviewItem"];
export const keyOf = (it: Item) => `${it.record_a.record_id}-${it.record_b.record_id}`;
const VERDICT_TEXT: Record<Verdict, string> = { same: "same person", different: "different people", unsure: "unsure" };

/** Why the linker queued a pair even though its score may be outside the uncertain band (set by the incremental linker). */
export const REASONS: Record<string, { label: string; detail: string }> = {
  ambiguous_bridge: { label: "between two entities", detail: "A new record matched two different entities almost equally well, so it was given its own entity and queued." },
  entity_bridge: { label: "joins two entities", detail: "A new record was attached to one entity but also matches another strongly; a person should decide whether they are the same." },
  sparse_record: { label: "only a name", detail: "A new record with no date of birth, phone, member number or address matched an existing patient by name; a name alone is never linked automatically." },
  score_in_review_band: { label: "plausible but below the link threshold", detail: "A new record was close to an existing entity but not close enough to join it." },
};

interface PairCardProps {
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
  canDecide: boolean;
  onAsk: (refresh: boolean) => void;
  onDecide: (v: Verdict, note: string) => void;
  onFocus: () => void;
}

function PairCard({ item, focused, index, note, setNote, suggestion, aiEnabled, asking, askError, busy, canDecide, onAsk, onDecide, onFocus }: PairCardProps) {
  const { record_a: a, record_b: b } = item;
  const aiOff = "AI assistance is off: add a provider key on the server";
  return (
    <div id={`pair-${index}`} onClick={onFocus} className={cn("rounded-card transition-shadow", focused && "ring-2 ring-brand-600 ring-offset-2 ring-offset-canvas")}>
      <Card>
        <div className="mb-4 flex flex-wrap items-center gap-x-3 gap-y-2 text-sm">
          <span className="grid size-6 place-items-center rounded-md bg-ink-100 text-xs font-semibold text-ink-700" aria-label={`Pair ${index + 1}`}>{index + 1}</span>
          <span className="font-semibold text-ink-900">Model score {item.score.toFixed(3)}</span>
          <span className="text-ink-600">{item.same_entity ? "currently in the same entity" : "currently in different entities"}</span>
          {item.review_reason && REASONS[item.review_reason] && (
            <Tooltip label={REASONS[item.review_reason].detail}>
              <span tabIndex={0}>
                <Badge tone="warn">Flagged: {REASONS[item.review_reason].label}</Badge>
              </span>
            </Tooltip>
          )}
          <span className="ml-auto flex gap-3">
            {a.entity_id != null && (
              <Link className="font-medium text-brand-700 underline decoration-brand-300 underline-offset-2" to={`/app/entities/${a.entity_id}`}>entity {a.entity_id}</Link>
            )}
            {b.entity_id != null && b.entity_id !== a.entity_id && (
              <Link className="font-medium text-brand-700 underline decoration-brand-300 underline-offset-2" to={`/app/entities/${b.entity_id}`}>entity {b.entity_id}</Link>
            )}
          </span>
        </div>
        <div className="grid gap-6 lg:grid-cols-[1.35fr_1fr]">
          <CompareTable a={a} b={b} />
          <div>
            <h4 className="mb-2 text-sm font-semibold text-ink-900">Why the model is unsure</h4>
            <Reasons reasons={item.reasons} />
          </div>
        </div>
        <div className="mt-4">
          {suggestion ? (
            <div className="space-y-1.5">
              <SuggestionCard
                s={suggestion}
                applying={busy}
                canApply={canDecide}
                onApply={() => onDecide(suggestion.verdict, `AI-assisted (${suggestion.llm_model ?? "assistant"}, ${suggestion.confidence} confidence): ${suggestion.rationale}`)}
              />
              <button className="text-xs font-medium text-ink-700 underline underline-offset-2 hover:text-ink-950 disabled:no-underline disabled:opacity-60" disabled={asking || !aiEnabled} onClick={() => onAsk(true)}>
                {asking ? "Asking again…" : "Ask again"}
              </button>
            </div>
          ) : (
            <Tooltip label={aiEnabled ? "Ask the language model for a second opinion (A)" : aiOff}>
              <span className="inline-block">
                <Button variant="soft" size="sm" loading={asking} disabled={!aiEnabled} onClick={() => onAsk(false)} icon={<Sparkles className="size-4" aria-hidden />}>
                  {asking ? "Thinking…" : "Ask AI for a second opinion"}
                </Button>
              </span>
            </Tooltip>
          )}
          {askError && <p role="alert" className="mt-1.5 text-sm font-medium text-bad-fg">{askError}</p>}
        </div>
        <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-line pt-4">
          <Input className="min-w-48 flex-1" placeholder="Note (optional)" aria-label={`Note for pair ${index + 1}`} value={note} onChange={(e) => setNote(e.target.value)} disabled={!canDecide} />
          <Button variant="success" disabled={busy || !canDecide} onClick={() => onDecide("same", note)} icon={<Check className="size-4" aria-hidden />}>
            Same person <Kbd>S</Kbd>
          </Button>
          <Button variant="danger" disabled={busy || !canDecide} onClick={() => onDecide("different", note)} icon={<X className="size-4" aria-hidden />}>
            Different people <Kbd>D</Kbd>
          </Button>
          <Button variant="secondary" disabled={busy || !canDecide} onClick={() => onDecide("unsure", note)} icon={<CircleHelp className="size-4" aria-hidden />}>
            Unsure <Kbd>U</Kbd>
          </Button>
        </div>
      </Card>
    </div>
  );
}

type Filter = "all" | "disagree" | "unsure";
const FILTERS: [Filter, string][] = [
  ["all", "All pairs"],
  ["disagree", "AI disagrees with the model"],
  ["unsure", "AI is unsure"],
];

export default function ReviewPage() {
  const qc = useQueryClient();
  const { user, canWrite } = useAuth();
  const openServer = user?.username === "guest";
  const [offset, setOffset] = useState(0);
  const [reviewer, setReviewer] = useState(() => localStorage.getItem("reviewer") || "reviewer");
  const [focus, setFocus] = useState(0);
  const [filter, setFilter] = useState<Filter>("all");
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [sugs, setSugs] = useState<Record<string, Suggestion>>({});
  const [asking, setAsking] = useState<Record<string, boolean>>({});
  const [askErr, setAskErr] = useState<Record<string, string>>({});
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(null);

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

  useEffect(() => localStorage.setItem("reviewer", reviewer), [reviewer]);
  useEffect(() => setFocus(0), [offset, filter]);

  const decide = useMutation({
    mutationFn: ({ item, verdict, note }: { item: Item; verdict: Verdict; note: string }) =>
      api.decide({
        record_a: item.record_a.record_id,
        record_b: item.record_b.record_id,
        verdict,
        reviewer: openServer ? reviewer : null, // a signed-in account is the reviewer of record; the server ignores a name sent with it
        note: note.trim() || null,
      }),
    onSuccess: (_d, v) => {
      toast.success("Decision saved", { description: `Records ${v.item.record_a.record_id} and ${v.item.record_b.record_id} marked ${VERDICT_TEXT[v.verdict]}.` });
      qc.invalidateQueries({ queryKey: ["queue"] });
      qc.invalidateQueries({ queryKey: ["stats"] });
    },
  });

  const ask = useCallback(async (it: Item, refresh: boolean) => {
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
  }, []);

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
  const latest = useRef({ shown, focus, notes });
  latest.current = { shown, focus, notes };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName) || el.isContentEditable || e.metaKey || e.ctrlKey || e.altKey) return;
      const { shown: list, focus: f, notes: n } = latest.current;
      const it = list[f];
      if (e.key === "j") setFocus((x) => Math.min(list.length - 1, x + 1));
      else if (e.key === "k") setFocus((x) => Math.max(0, x - 1));
      else if (it && canWrite && ["s", "d", "u"].includes(e.key) && !decide.isPending)
        decide.mutate({ item: it, verdict: e.key === "s" ? "same" : e.key === "d" ? "different" : "unsure", note: n[keyOf(it)] ?? "" });
      else if (it && e.key === "a" && aiEnabled) void ask(it, false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });
  useEffect(() => {
    document.getElementById(`pair-${focus}`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [focus]);

  const total = queue.data?.total;
  return (
    <>
      <PageHeader
        title="Review queue"
        description={
          total != null
            ? `${total.toLocaleString("en-US")} undecided pair${total === 1 ? "" : "s"}, most uncertain first. A decision merges or splits the entities at once and is kept in the history.`
            : "Pairs the model could not settle, most uncertain first."
        }
        actions={
          openServer && (
            <label className="flex items-center gap-2 text-sm text-ink-700">
              Reviewer
              <Input className="h-9 w-40" value={reviewer} onChange={(e) => setReviewer(e.target.value || "reviewer")} />
            </label>
          )
        }
      />

      {!canWrite && (
        <Notice tone="info" title="Read-only account" className="mb-4">
          Your role is viewer, so you can read the queue and the explanations but not record decisions.
        </Notice>
      )}

      <div className="sticky top-14 z-10 -mx-1 mb-4 flex flex-wrap items-center gap-2 rounded-xl border border-line bg-white/95 px-3 py-2 shadow-card backdrop-blur lg:top-0">
        <Tooltip label={aiEnabled ? "Get an AI second opinion on every pair on this page" : "AI assistance is off: add a provider key on the server"}>
          <span>
            <Button variant="soft" size="sm" disabled={!aiEnabled || !!progress || items.every((it) => sugFor(it))} onClick={prescreen} icon={<Sparkles className="size-4" aria-hidden />}>
              {progress ? `Asking AI… ${progress.done}/${progress.total}` : "Pre-screen this page with AI"}
            </Button>
          </span>
        </Tooltip>
        <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Show">
          {FILTERS.map(([f, label]) => (
            <button
              key={f}
              aria-pressed={filter === f}
              onClick={() => setFilter(f)}
              className={cn(
                "rounded-full border px-3 py-1 text-xs font-medium transition-colors",
                filter === f ? "border-brand-700 bg-brand-700 text-white" : "border-control bg-white text-ink-800 hover:bg-subtle",
              )}
            >
              {label}
            </button>
          ))}
        </div>
        <span className="ml-auto hidden items-center gap-1.5 text-xs text-ink-600 xl:flex">
          <Kbd>J</Kbd>/<Kbd>K</Kbd> move · <Kbd>S</Kbd> same · <Kbd>D</Kbd> different · <Kbd>U</Kbd> unsure · <Kbd>A</Kbd> ask AI
        </span>
      </div>

      {!status.isLoading && !aiEnabled && (
        <Notice tone="info" className="mb-4">
          AI second opinions are off because no provider key is configured. Reviewing works the same without them.
        </Notice>
      )}
      <ErrorNote error={queue.error ?? decide.error} className="mb-4" />

      <div className="space-y-5">
        {queue.isLoading && (
          <>
            <Skeleton className="h-72 w-full" />
            <Skeleton className="h-72 w-full" />
          </>
        )}
        {queue.data && items.length === 0 && (
          <EmptyState icon={ClipboardCheck} title="Nothing left to review">
            Every uncertain pair has a decision. New records that the model cannot place will appear here.
          </EmptyState>
        )}
        {items.length > 0 && shown.length === 0 && (
          <EmptyState title="No pair on this page matches that filter">Pre-screen the page with AI first, or choose “All pairs”.</EmptyState>
        )}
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
            canDecide={canWrite}
            onAsk={(r) => void ask(it, r)}
            onDecide={(v, n) => decide.mutate({ item: it, verdict: v, note: n })}
            onFocus={() => setFocus(i)}
          />
        ))}
      </div>

      {queue.data && queue.data.total > PAGE && (
        <nav className="mt-6 flex items-center justify-between" aria-label="Pages of the queue">
          <Button variant="secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))} icon={<ChevronLeft className="size-4" aria-hidden />}>
            Previous
          </Button>
          <span className="text-sm text-ink-600 tabular-nums">
            {offset + 1}–{Math.min(offset + PAGE, queue.data.total)} of {queue.data.total.toLocaleString("en-US")}
          </span>
          <Button variant="secondary" disabled={offset + PAGE >= queue.data.total} onClick={() => setOffset(offset + PAGE)}>
            Next <ChevronRight className="size-4" aria-hidden />
          </Button>
        </nav>
      )}
    </>
  );
}
