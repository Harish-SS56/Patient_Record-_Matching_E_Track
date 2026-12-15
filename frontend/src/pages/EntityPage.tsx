import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import EntityGraph from "../components/EntityGraph";
import { Card, ErrorNote, RecordLine } from "../components/ui";

export default function EntityPage({ entityId, onChange }: { entityId: number | null; onChange: (id: number | null) => void }) {
  const [text, setText] = useState(entityId?.toString() ?? "");
  const entity = useQuery({ queryKey: ["entity", entityId], queryFn: () => api.entity(entityId!), enabled: entityId != null });
  const graph = useQuery({ queryKey: ["graph", entityId], queryFn: () => api.graph(entityId!), enabled: entityId != null && entity.isSuccess });
  const status = useQuery({ queryKey: ["assistant-status"], queryFn: api.assistantStatus, staleTime: 60_000 });
  return (
    <div className="space-y-4">
      <form
        className="flex items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          const n = Number(text);
          onChange(Number.isInteger(n) && n > 0 ? n : null);
        }}
      >
        <label className="text-sm">
          <span className="block text-slate-600">Entity id</span>
          <input className="rounded border border-slate-300 px-2 py-1" inputMode="numeric" value={text} onChange={(e) => setText(e.target.value)} />
        </label>
        <button className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white">Show</button>
      </form>
      <ErrorNote error={entity.error} />
      {entity.data && (
        <>
          {entity.data.requested_entity_id !== entity.data.entity_id && (
            <p className="text-sm text-amber-900">
              Entity {entity.data.requested_entity_id} was merged into entity {entity.data.entity_id}.
            </p>
          )}
          <Card>
            <h2 className="mb-2 font-medium">
              Entity {entity.data.entity_id} · {entity.data.records.length} record{entity.data.records.length === 1 ? "" : "s"}
            </h2>
            <ul className="space-y-2">
              {entity.data.records.map((r) => (
                <li key={r.record_id}><RecordLine r={r} /></li>
              ))}
            </ul>
          </Card>
          {graph.data && graph.data.nodes.length > 1 && <EntityGraph key={graph.data.entity_id} graph={graph.data} aiEnabled={status.data?.enabled ?? false} />}
          <Card>
            <h3 className="mb-2 font-medium">History</h3>
            {entity.data.history.length === 0 ? (
              <p className="text-sm text-slate-600">No link changes recorded: all links come from the batch run.</p>
            ) : (
              <ul className="space-y-1 text-sm">
                {entity.data.history.map((h, i) => (
                  <li key={i}>
                    <span className="text-slate-500">{new Date(h.at).toLocaleString()}</span> · record {h.record_id}:{" "}
                    {h.from_entity_id ?? "none"} → {h.to_entity_id ?? "none"} <span className="text-slate-600">({h.reason})</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
