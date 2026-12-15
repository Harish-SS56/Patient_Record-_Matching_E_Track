import { useQuery } from "@tanstack/react-query";
import { Bot, Send, Square, Stethoscope, User as UserIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, chatStream, type ChatEvent } from "../api/client";
import { Markdown } from "../components/ai";
import { cn } from "../lib/cn";
import { Badge, Button, Card, Notice, PageHeader, Textarea } from "../ui";

type ToolCall = { id: string; name: string; input: Record<string, unknown>; ok?: boolean; summary?: string; output?: unknown };
type Msg = {
  id: number;
  role: "user" | "assistant";
  content: string;
  tools: ToolCall[];
  state: "streaming" | "done" | "error";
  error?: string;
  usage?: { tool_calls: number; input_tokens: number; output_tokens: number };
};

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
    <details className="group rounded-lg border border-line bg-subtle/60 text-xs">
      <summary className="flex cursor-pointer select-none items-center gap-2 px-2.5 py-1.5">
        <span className={cn("size-2 shrink-0 rounded-full", state === "running" ? "animate-pulse bg-warn-mid" : state === "ok" ? "bg-ok-mid" : "bg-bad-mid")} aria-hidden />
        <span className="font-medium text-ink-900">{TOOL_LABEL[t.name] ?? t.name}</span>
        <span className="truncate text-ink-600">{state === "running" ? "working…" : t.summary}</span>
        <span className="sr-only">{state}</span>
      </summary>
      <div className="space-y-1 border-t border-line px-2.5 py-2">
        <div className="text-ink-600">tool <code className="font-mono">{t.name}</code> with</div>
        <pre className="overflow-x-auto rounded bg-white p-2 font-mono text-ink-800">{JSON.stringify(t.input, null, 2)}</pre>
        {t.output !== undefined && (
          <>
            <div className="text-ink-600">result</div>
            <pre className="max-h-48 overflow-auto rounded bg-white p-2 font-mono text-ink-800">{JSON.stringify(t.output, null, 2).slice(0, 4000)}</pre>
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
  const chain = status.data?.providers ?? [];

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [msgs]);
  useEffect(() => () => abort.current?.abort(), []);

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
      <PageHeader
        title="Assistant"
        description="Ask about patients, matches or the system. It looks things up with read-only tools and shows each step."
        actions={
          status.data?.enabled && chain.length > 0 ? (
            <Badge tone="brand" icon={Stethoscope}>
              {chain[0].label} · {chain[0].model}
              {chain.length > 1 && ` (+${chain.length - 1} fallback${chain.length > 2 ? "s" : ""})`}
            </Badge>
          ) : undefined
        }
      />
      {!status.isLoading && !enabled && (
        <Notice tone="warn" title="The assistant is switched off">
          The server has no language-model key (Anthropic, Groq, NVIDIA or Hugging Face). Everything else in this app works without it.
        </Notice>
      )}
      {msgs.length === 0 && (
        <Card>
          <h2 className="font-semibold text-ink-900">Try one of these</h2>
          <p className="mb-4 mt-1 text-sm text-ink-600">
            It can only read; a person makes every decision on the Review page. All data here is synthetic.
          </p>
          <div className="flex flex-col gap-2">
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                disabled={!enabled}
                onClick={() => void send(s)}
                className="rounded-lg border border-line bg-white px-3.5 py-2.5 text-left text-sm text-ink-900 transition-colors hover:border-brand-400 hover:bg-brand-50 disabled:opacity-60"
              >
                {s}
              </button>
            ))}
          </div>
        </Card>
      )}
      <div className="space-y-5" aria-live="polite">
        {msgs.map((m) =>
          m.role === "user" ? (
            <div key={m.id} className="flex items-start justify-end gap-2.5">
              <div className="max-w-[85%] rounded-2xl rounded-tr-sm bg-brand-700 px-4 py-2.5 text-sm text-white">{m.content}</div>
              <span className="grid size-7 shrink-0 place-items-center rounded-full bg-ink-100 text-ink-700"><UserIcon className="size-4" aria-hidden /></span>
            </div>
          ) : (
            <div key={m.id} className="flex items-start gap-2.5">
              <span className="grid size-7 shrink-0 place-items-center rounded-full bg-brand-100 text-brand-800"><Bot className="size-4" aria-hidden /></span>
              <div className="min-w-0 max-w-[92%] flex-1 space-y-2">
                {m.tools.length > 0 && <div className="space-y-1">{m.tools.map((t) => <ToolChip key={t.id} t={t} />)}</div>}
                {(m.content || m.state === "streaming") && (
                  <div className="rounded-2xl rounded-tl-sm border border-line bg-white px-4 py-3 text-sm leading-relaxed text-ink-900 shadow-card">
                    {m.content ? <Markdown text={m.content} /> : <span className="text-ink-600">Thinking…</span>}
                    {m.state === "streaming" && m.content && <span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse bg-ink-400 align-middle" aria-hidden />}
                  </div>
                )}
                {m.error && <p role="alert" className="rounded-lg border border-bad-mid/40 bg-bad-bg px-3 py-2 text-sm text-bad-fg">{m.error}</p>}
                {m.usage && (
                  <p className="text-xs text-ink-600">
                    {m.usage.tool_calls} tool call{m.usage.tool_calls === 1 ? "" : "s"} · {m.usage.input_tokens.toLocaleString("en-US")} tokens in, {m.usage.output_tokens.toLocaleString("en-US")} out · {status.data?.agent_model}
                  </p>
                )}
              </div>
            </div>
          ),
        )}
        <div ref={bottom} />
      </div>
      <form
        className="sticky bottom-3 flex items-end gap-2 rounded-xl border border-control bg-white p-2 shadow-pop"
        onSubmit={(e) => {
          e.preventDefault();
          void send(text);
        }}
      >
        <Textarea
          aria-label="Your question"
          rows={2}
          value={text}
          disabled={!enabled}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              void send(text);
            }
          }}
          placeholder={enabled ? "Ask a question…  (Enter to send, Shift+Enter for a new line)" : "Assistant is off"}
          className="min-h-10 flex-1 resize-none"
          maxLength={4000}
        />
        {busy ? (
          <Button variant="secondary" onClick={() => abort.current?.abort()} icon={<Square className="size-4" aria-hidden />}>Stop</Button>
        ) : (
          <Button type="submit" disabled={!enabled || !text.trim()} icon={<Send className="size-4" aria-hidden />}>Send</Button>
        )}
      </form>
      {msgs.length > 0 && !busy && (
        <button className="self-center text-xs font-medium text-ink-700 underline underline-offset-2 hover:text-ink-950" onClick={() => setMsgs([])}>Start a new conversation</button>
      )}
    </div>
  );
}
