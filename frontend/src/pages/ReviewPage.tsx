import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, type ReviewItem } from "../api/client";
import { Card, CompareTable, EmptyState, ErrorNote, Reasons, ScoreBar, SourceTag } from "../components/ui";

const PAGE = 5;
const SOURCES = ["ALL", "HOSP", "CLINIC", "PHARM", "CLAIMS", "TELEHEALTH", "API"] as const;

function Item({
  item,
  reviewer,
  focused,
  onFocus,
  onOpenEntity,
  onVerdictDone,
}: {
  item: ReviewItem;
  reviewer: string;
  focused: boolean;
  onFocus: () => void;
  onOpenEntity: (id: number) => void;
  onVerdictDone: (action: string, verdict: string) => void;
}) {
  const qc = useQueryClient();
  const [note, setNote] = useState("");
  const decide = useMutation({
    mutationFn: (verdict: "same" | "different" | "unsure") =>
      api.decide({
        record_a: item.record_a.record_id,
        record_b: item.record_b.record_id,
        verdict,
        reviewer,
        note: note || null,
      }),
    onSuccess: (res, verdict) => {
      qc.invalidateQueries({ queryKey: ["queue"] });
      qc.invalidateQueries({ queryKey: ["queue-count"] });
      onVerdictDone(res.action, verdict);
    },
  });
  const { record_a: a, record_b: b } = item;

  useEffect(() => {
    if (!focused) return;
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) return;
      if (e.metaKey || e.ctrlKey || e.altKey || decide.isPending) return;
      const k = e.key.toLowerCase();
      if (k === "s") {
        e.preventDefault();
        decide.mutate("same");
      } else if (k === "d") {
        e.preventDefault();
        decide.mutate("different");
      } else if (k === "u") {
        e.preventDefault();
        decide.mutate("unsure");
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [focused, decide]);

  return (
    <div onClick={onFocus} className="outline-none">
      <Card className={`transition ${focused ? "border-sky-400 ring-2 ring-sky-500/80" : "hover:border-slate-300"}`}>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3 text-sm">
          <div className="flex flex-wrap items-center gap-2.5">
            <ScoreBar score={item.score} />
            <div className="flex items-center gap-1.5">
              <SourceTag source={a.source_system} />
              <span className="text-slate-400">↔</span>
              <SourceTag source={b.source_system} />
            </div>
            {item.review_reason && (
              <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-900 ring-1 ring-amber-300/70">
                {item.review_reason.replaceAll("_", " ")}
              </span>
            )}
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600">
              {item.same_entity ? "currently same entity" : "currently separate entities"}
            </span>
          </div>
          <div className="flex items-center gap-2 text-xs">
            {a.entity_id != null && (
              <button type="button" className="rounded-md bg-sky-50 px-2 py-1 font-semibold text-sky-800 hover:bg-sky-100" onClick={() => onOpenEntity(a.entity_id!)}>
                Entity #{a.entity_id}
              </button>
            )}
            {b.entity_id != null && b.entity_id !== a.entity_id && (
              <button type="button" className="rounded-md bg-sky-50 px-2 py-1 font-semibold text-sky-800 hover:bg-sky-100" onClick={() => onOpenEntity(b.entity_id!)}>
                Entity #{b.entity_id}
              </button>
            )}
          </div>
        </div>

        <div className="grid gap-5 lg:grid-cols-[1.25fr_1fr]">
          <CompareTable a={a} b={b} />
          <div className="rounded-xl border border-slate-200/80 bg-slate-50/50 p-3.5">
            <h4 className="mb-2.5 text-[11px] font-bold tracking-wider text-slate-500 uppercase">Model uncertainty drivers</h4>
            <Reasons reasons={item.reasons} />
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3.5">
          <input
            className="min-w-44 flex-1 rounded-xl border border-slate-300 px-3 py-2 text-sm placeholder:text-slate-400"
            placeholder="Stewardship audit note (optional)…"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            aria-label="Note"
          />
          <button
            type="button"
            className="rounded-xl bg-emerald-600 px-3.5 py-2 text-sm font-semibold text-white shadow-xs transition hover:bg-emerald-700"
            disabled={decide.isPending}
            onClick={() => decide.mutate("same")}
          >
            Same person <kbd className="ml-1 rounded bg-emerald-700 px-1.5 py-0.5 text-[10px]">S</kbd>
          </button>
          <button
            type="button"
            className="rounded-xl bg-rose-600 px-3.5 py-2 text-sm font-semibold text-white shadow-xs transition hover:bg-rose-700"
            disabled={decide.isPending}
            onClick={() => decide.mutate("different")}
          >
            Different people <kbd className="ml-1 rounded bg-rose-700 px-1.5 py-0.5 text-[10px]">D</kbd>
          </button>
          <button
            type="button"
            className="rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
            disabled={decide.isPending}
            onClick={() => decide.mutate("unsure")}
          >
            Unsure <kbd className="ml-1 rounded bg-slate-100 px-1.5 py-0.5 text-[10px]">U</kbd>
          </button>
        </div>
        <div className="mt-2">
          <ErrorNote error={decide.error} />
        </div>
      </Card>
    </div>
  );
}

export default function ReviewPage({
  onOpenEntity,
  onNotify,
}: {
  onOpenEntity: (id: number) => void;
  onNotify?: (msg: string) => void;
}) {
  const [offset, setOffset] = useState(0);
  const [reviewer, setReviewer] = useState("reviewer");
  const [sourceFilter, setSourceFilter] = useState<(typeof SOURCES)[number]>("ALL");
  const [focusedIdx, setFocusedIdx] = useState(0);
  const queue = useQuery({ queryKey: ["queue", offset], queryFn: () => api.queue(PAGE, offset) });

  const visible = useMemo(() => {
    const items = queue.data?.items ?? [];
    if (sourceFilter === "ALL") return items;
    return items.filter(
      (it) => it.record_a.source_system === sourceFilter || it.record_b.source_system === sourceFilter,
    );
  }, [queue.data?.items, sourceFilter]);

  useEffect(() => {
    setFocusedIdx(0);
  }, [offset, sourceFilter, visible.length]);

  useEffect(() => {
    const onNav = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) return;
      if (!visible.length) return;
      if (e.key === "j" || e.key === "ArrowDown") {
        e.preventDefault();
        setFocusedIdx((i) => Math.min(visible.length - 1, i + 1));
      } else if (e.key === "k" || e.key === "ArrowUp") {
        e.preventDefault();
        setFocusedIdx((i) => Math.max(0, i - 1));
      }
    };
    window.addEventListener("keydown", onNav);
    return () => window.removeEventListener("keydown", onNav);
  }, [visible.length]);

  const handleVerdictDone = useCallback(
    (action: string, verdict: string) => {
      onNotify?.(`Decision "${verdict}" saved (${action})`);
    },
    [onNotify],
  );

  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-center justify-between gap-3 py-3.5">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <h2 className="text-sm font-bold text-slate-900">
              {queue.data ? `${queue.data.total} undecided pair${queue.data.total === 1 ? "" : "s"}` : "Loading review queue…"}
            </h2>
            <span className="rounded-full bg-sky-50 px-2 py-0.5 text-[11px] font-medium text-sky-800 ring-1 ring-sky-200">
              Bridges prioritized
            </span>
          </div>
          <p className="text-xs text-slate-500">
            Shortcuts: <kbd className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px]">S</kbd> same ·{" "}
            <kbd className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px]">D</kbd> different ·{" "}
            <kbd className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px]">U</kbd> unsure ·{" "}
            <kbd className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px]">J</kbd>/<kbd className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px]">K</kbd> navigate
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-sm">
          <label className="flex items-center gap-1.5">
            <span className="text-xs font-semibold text-slate-600">Source</span>
            <select
              aria-label="Filter by source system"
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
              value={sourceFilter}
              onChange={(e) => setSourceFilter(e.target.value as (typeof SOURCES)[number])}
            >
              {SOURCES.map((s) => (
                <option key={s} value={s}>
                  {s === "ALL" ? "All sources" : s}
                </option>
              ))}
            </select>
          </label>
          <label className="flex items-center gap-1.5">
            <span className="text-xs font-semibold text-slate-600">Reviewer</span>
            <input
              className="w-32 rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
              value={reviewer}
              onChange={(e) => setReviewer(e.target.value || "reviewer")}
            />
          </label>
        </div>
      </Card>

      <ErrorNote error={queue.error} />

      {queue.data && visible.length === 0 && (
        <EmptyState
          title={sourceFilter === "ALL" ? "Nothing left to review" : `No items for ${sourceFilter} on this page`}
          description={
            sourceFilter === "ALL"
              ? "All queued candidate pairs and ambiguous bridges have been resolved."
              : "Clear the source filter or advance to another page."
          }
          action={
            sourceFilter !== "ALL" ? (
              <button
                type="button"
                className="rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
                onClick={() => setSourceFilter("ALL")}
              >
                Show all sources
              </button>
            ) : undefined
          }
        />
      )}

      {visible.map((it, idx) => (
        <Item
          key={`${it.record_a.record_id}-${it.record_b.record_id}`}
          item={it}
          reviewer={reviewer}
          focused={idx === focusedIdx}
          onFocus={() => setFocusedIdx(idx)}
          onOpenEntity={onOpenEntity}
          onVerdictDone={handleVerdictDone}
        />
      ))}

      <div className="flex items-center justify-between gap-2 pt-1">
        <div className="flex gap-2">
          <button
            type="button"
            className="rounded-xl border border-slate-300 bg-white px-3.5 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
            disabled={offset === 0}
            onClick={() => setOffset(Math.max(0, offset - PAGE))}
          >
            Previous
          </button>
          <button
            type="button"
            className="rounded-xl border border-slate-300 bg-white px-3.5 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
            disabled={!queue.data || offset + PAGE >= queue.data.total}
            onClick={() => setOffset(offset + PAGE)}
          >
            Next
          </button>
        </div>
        {queue.data && queue.data.total > 0 && (
          <span className="font-mono text-xs text-slate-500">
            Showing {offset + 1}–{Math.min(offset + PAGE, queue.data.total)} of {queue.data.total}
          </span>
        )}
      </div>
    </div>
  );
}
