import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "./api/client";
import EntityPage from "./pages/EntityPage";
import MatchPage from "./pages/MatchPage";
import MetricsPage from "./pages/MetricsPage";
import ReviewPage from "./pages/ReviewPage";

const TABS = ["Match", "Review", "Entity", "Metrics"] as const;
type Tab = (typeof TABS)[number];

export default function App() {
  const [tab, setTab] = useState<Tab>("Match");
  const [entityId, setEntityId] = useState<number | null>(null);
  const version = useQuery({ queryKey: ["version"], queryFn: api.version });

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
        <p className="text-xs text-slate-500">
          {version.data
            ? `model ${version.data.model?.name ?? "none"} · api ${version.data.api_version} · ${version.data.git_sha}`
            : version.isError
              ? "API not reachable"
              : "…"}
        </p>
      </header>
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
        {tab === "Metrics" && <MetricsPage />}
      </main>
    </div>
  );
}
