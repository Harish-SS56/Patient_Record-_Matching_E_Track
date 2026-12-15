import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../api/client";
import { Card, CompareTable, ErrorNote, Reasons } from "../components/ui";

const PAGE = 5;

function Item({ item, reviewer, onOpenEntity }: { item: Schemas["ReviewItem"]; reviewer: string; onOpenEntity: (id: number) => void }) {
  const qc = useQueryClient();
  const [note, setNote] = useState("");
  const decide = useMutation({
    mutationFn: (verdict: Schemas["DecisionIn"]["verdict"]) =>
      api.decide({ record_a: item.record_a.record_id, record_b: item.record_b.record_id, verdict, reviewer, note: note || null }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["queue"] }),
  });
  const { record_a: a, record_b: b } = item;
  return (
    <Card>
      <div className="mb-3 flex flex-wrap items-center gap-3 text-sm">
        <span className="font-medium">Model score {item.score.toFixed(3)}</span>
        <span className="text-slate-600">
          {item.same_entity ? "currently in the same entity" : "currently in different entities"}
        </span>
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
      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
        <input
          className="min-w-48 flex-1 rounded border border-slate-300 px-2 py-1 text-sm"
          placeholder="note (optional)"
          value={note}
          onChange={(e) => setNote(e.target.value)}
          aria-label="Note"
        />
        <button className="rounded bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white" disabled={decide.isPending} onClick={() => decide.mutate("same")}>
          Same person
        </button>
        <button className="rounded bg-rose-600 px-3 py-1.5 text-sm font-medium text-white" disabled={decide.isPending} onClick={() => decide.mutate("different")}>
          Different people
        </button>
        <button className="rounded border border-slate-300 px-3 py-1.5 text-sm" disabled={decide.isPending} onClick={() => decide.mutate("unsure")}>
          Unsure
        </button>
      </div>
      <div className="mt-2"><ErrorNote error={decide.error} /></div>
    </Card>
  );
}

export default function ReviewPage({ onOpenEntity }: { onOpenEntity: (id: number) => void }) {
  const [offset, setOffset] = useState(0);
  const [reviewer, setReviewer] = useState("reviewer");
  const queue = useQuery({ queryKey: ["queue", offset], queryFn: () => api.queue(PAGE, offset) });
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          {queue.data ? `${queue.data.total} undecided pairs, most uncertain first.` : "Loading the queue…"} A decision merges or splits
          the entities straight away and is kept in the history.
        </p>
        <label className="text-sm">
          <span className="mr-2 text-slate-600">Reviewer</span>
          <input className="rounded border border-slate-300 px-2 py-1" value={reviewer} onChange={(e) => setReviewer(e.target.value || "reviewer")} />
        </label>
      </div>
      <ErrorNote error={queue.error} />
      {queue.data?.items.length === 0 && <Card>Nothing left to review.</Card>}
      {queue.data?.items.map((it) => (
        <Item key={`${it.record_a.record_id}-${it.record_b.record_id}`} item={it} reviewer={reviewer} onOpenEntity={onOpenEntity} />
      ))}
      <div className="flex gap-2">
        <button className="rounded border border-slate-300 px-3 py-1 text-sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
          Previous
        </button>
        <button
          className="rounded border border-slate-300 px-3 py-1 text-sm"
          disabled={!queue.data || offset + PAGE >= queue.data.total}
          onClick={() => setOffset(offset + PAGE)}
        >
          Next
        </button>
      </div>
    </div>
  );
}
