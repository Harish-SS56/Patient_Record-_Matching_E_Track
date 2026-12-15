import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api, chatStream, type ChatEvent } from "../api/client";
import { Markdown } from "../components/ai";
import { Card } from "../components/ui";

type ToolCall = { id: string; name: string; input: Record<string, unknown>; ok?: boolean; summary?: string; output?: unknown };
type Msg = { id: number; role: "user" | "assistant"; content: string; tools: ToolCall[]; state: "streaming" | "done" | "error"; error?: string; usage?: { tool_calls: number; input_tokens: number; output_tokens: number } };

const TOOL_LABEL: Record<string, string> = {
  search_patients: "Searched patients",
  get_entity: "Opened an entity",
  get_record: "Opened a record",
  compare_records: "Compared two records",
  review_queue: "Looked at the review queue",
  system_overview: "Checked system statistics",
  search_docs: "Searched the documentation",
  sql_query: "Ran a read-only query",
  propose_decision: "Left a suggestion for a reviewer",
};

const SUGGESTIONS = [
  "Who is Mike Walker born 1981-01-28, and are there other records for him?",
  "How many records does each source have, and which fields are least complete?",
  "What is the pairwise F1 of the model, and how does it compare with the rules baseline?",
  "Show me the most uncertain pair waiting for review and explain why it is hard.",
  "How does the system handle twins and Jr/Sr pairs?",
];

function ToolChip({ t }: { t: ToolCall }) {
  const state = t.ok === undefined ? "running" : t.ok ? "ok" : "failed";
  return (
    <details className="group rounded-md border border-slate-200 bg-slate-50 text-xs">
      <summary className="flex cursor-pointer select-none items-center gap-2 px-2 py-1">
        <span className={`h-2 w-2 rounded-full ${state === "running" ? "animate-pulse bg-amber-500" : state === "ok" ? "bg-emerald-500" : "bg-rose-500"}`} aria-hidden />
        <span className="font-medium text-slate-800">{TOOL_LABEL[t.name] ?? t.name}</span>
        <span className="truncate text-slate-500">{state === "running" ? "working…" : t.summary}</span>
        <span className="sr-only">{state}</span>
      </summary>
      <div className="space-y-1 border-t border-slate-200 px-2 py-1.5">
        <div className="text-slate-500">tool <code>{t.name}</code> with</div>
        <pre className="overflow-x-auto rounded bg-white p-1.5">{JSON.stringify(t.input, null, 2)}</pre>
        {t.output !== undefined && (
          <>
            <div className="text-slate-500">result</div>
            <pre className="max-h-48 overflow-auto rounded bg-white p-1.5">{JSON.stringify(t.output, null, 2).slice(0, 4000)}</pre>
          </>
        )}
      </div>
    </details>
  );
}

export default function AssistantPage() {
  const status = useQuery({ queryKey: ["assistant-status"], queryFn: api.assistantStatus, staleTime: 60_000 });
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const abort = useRef<AbortController | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const nextId = useRef(1);
  const busy = msgs.some((m) => m.state === "streaming");
  const enabled = status.data?.enabled ?? false;

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [msgs]);

  const patch = (id: number, fn: (m: Msg) => Msg) => setMsgs((all) => all.map((m) => (m.id === id ? fn(m) : m)));

  const send = async (question: string) => {
    const q = question.trim();
    if (!q || busy || !enabled) return;
    const history = [...msgs.filter((m) => m.content), { id: 0, role: "user" as const, content: q, tools: [], state: "done" as const }];
    const userMsg: Msg = { id: nextId.current++, role: "user", content: q, tools: [], state: "done" };
    const aiMsg: Msg = { id: nextId.current++, role: "assistant", content: "", tools: [], state: "streaming" };
    setMsgs((all) => [...all, userMsg, aiMsg]);
    setText("");
    abort.current = new AbortController();
    const onEvent = (e: ChatEvent) => {
      if (e.type === "text") patch(aiMsg.id, (m) => ({ ...m, content: m.content + e.delta }));
      else if (e.type === "tool_use") patch(aiMsg.id, (m) => ({ ...m, tools: [...m.tools, { id: e.id, name: e.name, input: e.input }] }));
      else if (e.type === "tool_result")
        patch(aiMsg.id, (m) => ({ ...m, tools: m.tools.map((t) => (t.id === e.id ? { ...t, ok: e.ok, summary: e.summary, output: e.output } : t)) }));
      else if (e.type === "done") patch(aiMsg.id, (m) => ({ ...m, state: "done", usage: e.usage }));
      else if (e.type === "error") patch(aiMsg.id, (m) => ({ ...m, state: "error", error: e.message }));
    };
    try {
      await chatStream(history.map((m) => ({ role: m.role, content: m.content })), onEvent, abort.current.signal);
      patch(aiMsg.id, (m) => (m.state === "streaming" ? { ...m, state: "done" } : m));
    } catch (err) {
      if ((err as Error).name === "AbortError") patch(aiMsg.id, (m) => ({ ...m, state: "done", content: m.content + (m.content ? "\n\n" : "") + "(stopped)" }));
      else patch(aiMsg.id, (m) => ({ ...m, state: "error", error: err instanceof Error ? err.message : String(err) }));
    }
  };

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-4">
      {!status.isLoading && !enabled && (
        <Card className="border-amber-300 bg-amber-50 text-sm text-amber-900">
          The assistant is switched off because the server has no <code>ANTHROPIC_API_KEY</code>. Everything else in this app works without it.
        </Card>
      )}
      {msgs.length === 0 && (
        <Card>
          <h2 className="font-medium">Ask about the patients, the matches or the system</h2>
          <p className="mb-3 mt-1 text-sm text-slate-600">
            The assistant looks things up with tools, against the live database and the project documentation, and shows each step. It can only read; a person
            makes every decision on the Review page. All data here is synthetic.
          </p>
          <div className="flex flex-col gap-1.5">
            {SUGGESTIONS.map((s) => (
              <button key={s} disabled={!enabled} onClick={() => send(s)} className="rounded border border-slate-200 px-3 py-2 text-left text-sm text-slate-800 hover:bg-slate-50">
                {s}
              </button>
            ))}
          </div>
        </Card>
      )}
      <div className="space-y-4" aria-live="polite">
        {msgs.map((m) =>
          m.role === "user" ? (
            <div key={m.id} className="ml-auto max-w-[85%] rounded-2xl rounded-br-sm bg-blue-600 px-4 py-2 text-sm text-white">{m.content}</div>
          ) : (
            <div key={m.id} className="max-w-[95%] space-y-2">
              {m.tools.length > 0 && <div className="space-y-1">{m.tools.map((t) => <ToolChip key={t.id} t={t} />)}</div>}
              {(m.content || m.state === "streaming") && (
                <div className="rounded-2xl rounded-bl-sm border border-slate-200 bg-white px-4 py-2.5 text-sm leading-relaxed text-slate-900">
                  {m.content ? <Markdown text={m.content} /> : <span className="text-slate-500">Thinking…</span>}
                  {m.state === "streaming" && m.content && <span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse bg-slate-400 align-middle" aria-hidden />}
                </div>
              )}
              {m.error && <p role="alert" className="rounded border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-900">{m.error}</p>}
              {m.usage && (
                <p className="text-xs text-slate-500">
                  {m.usage.tool_calls} tool call{m.usage.tool_calls === 1 ? "" : "s"} · {m.usage.input_tokens.toLocaleString("en-US")} tokens in, {m.usage.output_tokens.toLocaleString("en-US")} out · {status.data?.agent_model}
                </p>
              )}
            </div>
          ),
        )}
        <div ref={bottom} />
      </div>
      <form
        className="sticky bottom-3 flex items-end gap-2 rounded-xl border border-slate-300 bg-white p-2 shadow-md"
        onSubmit={(e) => {
          e.preventDefault();
          send(text);
        }}
      >
        <textarea
          aria-label="Your question"
          rows={2}
          value={text}
          disabled={!enabled}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send(text);
            }
          }}
          placeholder={enabled ? "Ask a question…  (Enter to send, Shift+Enter for a new line)" : "Assistant is off"}
          className="min-h-10 flex-1 resize-none rounded px-2 py-1 text-sm focus:outline-none"
          maxLength={4000}
        />
        {busy ? (
          <button type="button" className="rounded border border-slate-300 px-3 py-1.5 text-sm" onClick={() => abort.current?.abort()}>Stop</button>
        ) : (
          <button className="rounded bg-blue-600 px-4 py-1.5 text-sm font-medium text-white" disabled={!enabled || !text.trim()}>Send</button>
        )}
      </form>
      {msgs.length > 0 && !busy && (
        <button className="self-center text-xs text-slate-500 underline" onClick={() => setMsgs([])}>Start a new conversation</button>
      )}
    </div>
  );
}
