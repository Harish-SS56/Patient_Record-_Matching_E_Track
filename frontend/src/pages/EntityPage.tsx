import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api } from "../api/client";
import { Card, EmptyState, ErrorNote, RecordLine, SourceTag } from "../components/ui";

export default function EntityPage({ entityId, onChange }: { entityId: number | null; onChange: (id: number | null) => void }) {
  const [text, setText] = useState(entityId?.toString() ?? "");
  useEffect(() => {
    setText(entityId?.toString() ?? "");
  }, [entityId]);

  const entity = useQuery({ queryKey: ["entity", entityId], queryFn: () => api.entity(entityId!), enabled: entityId != null });

  const lead = entity.data?.records[0];
  const distinctSources = Array.from(new Set(entity.data?.records.map((r) => r.source_system) ?? []));

  return (
    <div className="space-y-4">
      <Card>
        <form
          className="flex flex-wrap items-end justify-between gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            const n = Number(text);
            onChange(Number.isInteger(n) && n > 0 ? n : null);
          }}
        >
          <div className="flex flex-wrap items-end gap-2.5">
            <label className="text-sm">
              <span className="block text-xs font-semibold text-slate-600">Entity ID</span>
              <input
                className="mt-1 w-44 rounded-xl border border-slate-300 px-3 py-2 text-sm"
                inputMode="numeric"
                placeholder="e.g. 14"
                value={text}
                onChange={(e) => setText(e.target.value)}
              />
            </label>
            <button className="rounded-xl bg-sky-600 px-4 py-2 text-sm font-semibold text-white shadow-xs hover:bg-sky-700">
              Inspect entity
            </button>
          </div>
          <p className="text-xs text-slate-500">Merged entities automatically resolve to their surviving canonical ID.</p>
        </form>
      </Card>

      <ErrorNote error={entity.error} />

      {entityId == null && (
        <EmptyState
          title="Select a patient entity"
          description="Enter an entity ID above, or click any Entity link from Patient Lookup or the Stewardship Queue to inspect cross-system records and merge history."
        />
      )}

      {entity.data && (
        <>
          {entity.data.requested_entity_id !== entity.data.entity_id && (
            <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
              Entity <b>#{entity.data.requested_entity_id}</b> was merged into surviving canonical entity{" "}
              <b>#{entity.data.entity_id}</b>.
            </div>
          )}

          <Card className="border-t-4 border-t-sky-600">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <p className="text-[11px] font-semibold tracking-wider text-slate-500 uppercase">Canonical Patient Entity</p>
                <h2 className="mt-1 text-xl font-bold text-slate-900 capitalize">
                  {lead ? [lead.given_name, lead.middle_initial, lead.family_name].filter(Boolean).join(" ") : `Entity #${entity.data.entity_id}`}
                </h2>
                <p className="mt-1 text-sm text-slate-600">
                  Entity <span className="font-mono font-semibold">#{entity.data.entity_id}</span> ·{" "}
                  {entity.data.records.length} linked record{entity.data.records.length === 1 ? "" : "s"}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                {distinctSources.map((s) => (
                  <SourceTag key={s} source={s} />
                ))}
              </div>
            </div>
          </Card>

          <Card>
            <h3 className="mb-3 text-sm font-bold tracking-wide text-slate-800 uppercase">Linked Source Records</h3>
            <ul className="divide-y divide-slate-100">
              {entity.data.records.map((r) => (
                <li key={r.record_id} className="py-2.5 first:pt-0 last:pb-0">
                  <RecordLine r={r} />
                </li>
              ))}
            </ul>
          </Card>

          <Card>
            <h3 className="mb-3 text-sm font-bold tracking-wide text-slate-800 uppercase">Audit & Link Provenance</h3>
            {entity.data.history.length === 0 ? (
              <p className="text-sm text-slate-600">No link changes recorded: all links originate from the batch clustering run.</p>
            ) : (
              <ul className="space-y-2.5 text-sm">
                {entity.data.history.map((h, i) => {
                  const isHuman = h.reason.startsWith("human:");
                  return (
                    <li key={i} className="flex flex-wrap items-center gap-2.5 border-l-2 border-sky-200 pl-3.5">
                      <span
                        className={`h-2 w-2 rounded-full ${isHuman ? "bg-emerald-500" : "bg-sky-500"}`}
                        aria-hidden
                      />
                      <span className="font-mono text-xs text-slate-500">{new Date(h.at).toLocaleString()}</span>
                      <span className="text-slate-800">
                        record <b>#{h.record_id}</b>: {h.from_entity_id ?? "none"} → {h.to_entity_id ?? "none"}
                      </span>
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">{h.reason}</span>
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
