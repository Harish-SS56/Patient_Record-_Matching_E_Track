import { useQuery } from "@tanstack/react-query";
import { History, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api/client";
import EntityGraph from "../components/EntityGraph";
import { RecordLine } from "../components/record";
import { Button, Card, CardHeader, EmptyState, ErrorNote, Field, Input, Notice, PageHeader, Skeleton } from "../ui";

/** The id in the address, if it is a whole number above zero. */
export function parseEntityId(raw: string | undefined): number | null {
  if (raw == null || !/^\d+$/.test(raw)) return null;
  const n = Number(raw);
  return Number.isSafeInteger(n) && n > 0 ? n : null;
}

export default function EntityPage() {
  const { entityId: raw } = useParams();
  const navigate = useNavigate();
  const entityId = parseEntityId(raw);
  const [text, setText] = useState(raw ?? "");
  const [formError, setFormError] = useState<string | null>(null);
  useEffect(() => setText(raw ?? ""), [raw]);

  const entity = useQuery({ queryKey: ["entity", entityId], queryFn: () => api.entity(entityId!), enabled: entityId != null });
  const graph = useQuery({ queryKey: ["graph", entityId], queryFn: () => api.graph(entityId!), enabled: entityId != null && entity.isSuccess });
  const status = useQuery({ queryKey: ["assistant-status"], queryFn: api.assistantStatus, staleTime: 60_000 });

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const n = parseEntityId(text.trim());
    if (n == null) return setFormError("Enter a whole number above zero, for example 1203.");
    setFormError(null);
    navigate(`/app/entities/${n}`);
  };

  return (
    <>
      <PageHeader title="Entity explorer" description="Everything known about one patient: the records linked to them, how those records relate and every change to the links." />
      <form className="mb-6 flex max-w-md items-end gap-2" onSubmit={submit}>
        <Field label="Entity number" error={formError} className="flex-1">
          {(p) => <Input {...p} inputMode="numeric" value={text} onChange={(e) => setText(e.target.value)} placeholder="for example 1203" invalid={!!formError} />}
        </Field>
        <Button type="submit" icon={<Search className="size-4" aria-hidden />}>Show</Button>
      </form>

      {raw != null && entityId == null && <Notice tone="warn" title="That is not an entity number">Entity numbers are whole numbers above zero.</Notice>}
      {raw == null && (
        <EmptyState icon={Search} title="Pick an entity">
          Type an entity number above, or follow an “entity” link from a match or a review pair.
        </EmptyState>
      )}
      {entity.isLoading && <Skeleton className="h-40 w-full" />}
      <ErrorNote error={entity.error} />

      {entity.data && (
        <div className="space-y-5">
          {entity.data.requested_entity_id !== entity.data.entity_id && (
            <Notice tone="warn">Entity {entity.data.requested_entity_id} was merged into entity {entity.data.entity_id}, which is shown below.</Notice>
          )}
          <Card>
            <CardHeader title={`Entity ${entity.data.entity_id}`} description={`${entity.data.records.length} record${entity.data.records.length === 1 ? "" : "s"} linked`} />
            <ul className="divide-y divide-line">
              {entity.data.records.map((r) => (
                <li key={r.record_id} className="py-2.5 first:pt-0 last:pb-0">
                  <RecordLine r={r} />
                </li>
              ))}
            </ul>
          </Card>
          {graph.data && graph.data.nodes.length > 1 && <EntityGraph key={graph.data.entity_id} graph={graph.data} aiEnabled={status.data?.enabled ?? false} />}
          <Card>
            <CardHeader title="History" description="Every time a record moved between entities." />
            {entity.data.history.length === 0 ? (
              <p className="flex items-center gap-2 text-sm text-ink-600">
                <History className="size-4" aria-hidden /> No link changes recorded: all links come from the batch run.
              </p>
            ) : (
              <ol className="space-y-1.5 text-sm">
                {entity.data.history.map((h, i) => (
                  <li key={i} className="text-ink-800">
                    <span className="tabular-nums text-ink-600">{new Date(h.at).toLocaleString()}</span> · record {h.record_id}: {h.from_entity_id ?? "none"} → {h.to_entity_id ?? "none"}{" "}
                    <span className="text-ink-600">({h.reason})</span>
                  </li>
                ))}
              </ol>
            )}
          </Card>
        </div>
      )}
    </>
  );
}
