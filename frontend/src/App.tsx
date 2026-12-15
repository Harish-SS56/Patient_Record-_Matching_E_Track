import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "./api/client";
import TokenGate from "./components/TokenGate";
import AssistantPage from "./pages/AssistantPage";
import EntityPage from "./pages/EntityPage";
import MatchPage from "./pages/MatchPage";
import MetricsPage from "./pages/MetricsPage";
import ReviewPage from "./pages/ReviewPage";

const TABS = ["Match", "Review", "Entity", "Assistant", "Metrics"] as const;
type Tab = (typeof TABS)[number];

export default function App() {
  const [tab, setTab] = useState<Tab>("Match");
  const [entityId, setEntityId] = useState<number | null>(null);
  const version = useQuery({ queryKey: ["version"], queryFn: api.version });
  const ai = useQuery({ queryKey: ["assistant-status"], queryFn: api.assistantStatus, staleTime: 60_000 });

  const openEntity = (id: number) => {
    setEntityId(id);
    setTab("Entity");
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-6">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-2xl font-semibold">Patient record matching</h1>
          <p className="text-sm text-slate-600">Find a patient across sources, link new records, review the uncertain ones.</p>
        </div>
        <p className="flex flex-wrap items-center justify-end gap-2 text-xs text-slate-500">
          {ai.data && (
            <span className={`rounded-full px-2 py-0.5 ring-1 ${ai.data.enabled ? "bg-indigo-50 text-indigo-800 ring-indigo-200" : "bg-slate-100 text-slate-600 ring-slate-300"}`}>
              {ai.data.enabled ? `AI assistant on${ai.data.provider ? ` (${ai.data.provider === "groq" ? "Groq" : "Anthropic"})` : ""}` : "AI assistant off"}
            </span>
          )}
          {version.data
            ? `model ${version.data.model?.name ?? "none"} · api ${version.data.api_version} · ${version.data.git_sha}`
            : version.isError
              ? "API not reachable"
              : "…"}
        </p>
      </header>
      <TokenGate />
      <nav className="mb-5 flex gap-1 border-b border-slate-200" aria-label="Sections">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            aria-current={tab === t ? "page" : undefined}
            className={`-mb-px border-b-2 px-4 py-2 text-sm font-medium ${
              tab === t ? "border-blue-600 text-blue-700" : "border-transparent text-slate-600 hover:text-slate-900"
            }`}
          >
            {t}
          </button>
        ))}
      </nav>
      <main>
        {tab === "Match" && <MatchPage onOpenEntity={openEntity} />}
        {tab === "Review" && <ReviewPage onOpenEntity={openEntity} />}
        {tab === "Entity" && <EntityPage entityId={entityId} onChange={setEntityId} />}
        {tab === "Assistant" && <AssistantPage />}
        {tab === "Metrics" && <MetricsPage />}
      </main>
    </div>
  );
}
