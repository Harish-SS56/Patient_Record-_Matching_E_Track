import { useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";
import { api } from "./api/client";
import { Toast } from "./components/ui";
import EntityPage from "./pages/EntityPage";
import MatchPage from "./pages/MatchPage";
import MetricsPage from "./pages/MetricsPage";
import ReviewPage from "./pages/ReviewPage";

const NAV = [
  { id: "Match", title: "Patient Lookup", desc: "Search & incremental link", icon: "M21 21l-4.35-4.35M10.5 18a7.5 7.5 0 100-15 7.5 7.5 0 000 15z" },
  { id: "Review", title: "Stewardship Queue", desc: "Resolve uncertain bridges", icon: "M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" },
  { id: "Entity", title: "Entity Graph", desc: "Linked records & history", icon: "M17 20h5v-2a3 3 0 00-5.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M15 7a3 3 0 11-6 0 3 3 0 016 0z" },
  { id: "Metrics", title: "Quality Telemetry", desc: "Evaluation & thresholds", icon: "M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6m6 0h6m-6 0V9a2 2 0 012-2h2a2 2 0 012 2v10m0 0h2a2 2 0 002-2v-4a2 2 0 00-2-2h-2" },
] as const;
type Tab = (typeof NAV)[number]["id"];

function NavIcon({ d }: { d: string }) {
  return (
    <svg className="h-4 w-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d={d} />
    </svg>
  );
}

export default function App() {
  const [tab, setTab] = useState<Tab>("Match");
  const [entityId, setEntityId] = useState<number | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const version = useQuery({ queryKey: ["version"], queryFn: api.version });
  const queueCount = useQuery({ queryKey: ["queue-count"], queryFn: () => api.queue(1, 0), staleTime: 15_000 });

  useEffect(() => {
    if (!toast) return;
    const id = window.setTimeout(() => setToast(null), 4000);
    return () => window.clearTimeout(id);
  }, [toast]);

  const notify = useCallback((msg: string) => setToast(msg), []);

  const openEntity = (id: number) => {
    setEntityId(id);
    setTab("Entity");
  };

  const activeNav = NAV.find((n) => n.id === tab)!;

  return (
    <div className="min-h-screen bg-[#f4f7fb] text-slate-900">
      <div className="flex min-h-screen flex-col lg:flex-row">
        {/* Clinical Left Sidebar (Desktop) / Compact Top Header (Mobile) */}
        <aside className="border-b border-slate-200/80 bg-slate-950 text-slate-100 lg:flex lg:w-68 lg:shrink-0 lg:flex-col lg:border-r lg:border-b-0">
          <div className="flex items-center justify-between px-5 py-4 lg:border-b lg:border-slate-800/90 lg:py-5">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-sky-400 to-teal-500 font-bold text-slate-950 shadow-sm" aria-hidden>
                <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.3" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M22 12h-4l-3 9L9 3l-3 9H2" />
                </svg>
              </div>
              <div>
                <p className="text-sm font-bold tracking-tight text-white">ValueHealth EMPI</p>
                <p className="text-[11px] font-medium text-slate-400">Master Patient Index</p>
              </div>
            </div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-2.5 py-1 text-[11px] text-slate-300 ring-1 ring-slate-800 lg:hidden">
              <span className={`h-2 w-2 rounded-full ${version.data?.model ? "bg-emerald-400" : "bg-amber-400"}`} />
              {version.data?.model ? "Online" : "Connecting"}
            </span>
          </div>

          <nav className="flex gap-1 overflow-x-auto px-3 pb-3 lg:flex-1 lg:flex-col lg:gap-1.5 lg:px-3 lg:py-4" aria-label="Sections">
            {NAV.map((item) => {
              const active = tab === item.id;
              const pending = item.id === "Review" ? queueCount.data?.total : undefined;
              return (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  aria-current={active ? "page" : undefined}
                  className={`flex shrink-0 items-center justify-between gap-2.5 rounded-xl px-3.5 py-2.5 text-left transition ${
                    active
                      ? "bg-sky-600 text-white shadow-sm"
                      : "text-slate-300 hover:bg-slate-900 hover:text-white"
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <NavIcon d={item.icon} />
                    <div>
                      <p className="text-sm font-semibold leading-none">{item.id}</p>
                      <p className={`mt-1 hidden text-[11px] lg:block ${active ? "text-sky-100" : "text-slate-400"}`}>
                        {item.desc}
                      </p>
                    </div>
                  </div>
                  {pending != null && pending > 0 && (
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-bold tabular-nums ${
                        active ? "bg-white/20 text-white" : "bg-amber-400/20 text-amber-300 ring-1 ring-amber-400/40"
                      }`}
                    >
                      {pending}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          <div className="hidden border-t border-slate-800/90 p-4 lg:block">
            <div className="rounded-xl bg-slate-900/90 p-3 text-xs ring-1 ring-slate-800">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-300">Engine Status</span>
                <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-emerald-400">
                  <span
                    className={`h-2 w-2 rounded-full ${
                      version.data?.model ? "bg-emerald-400" : version.isError ? "bg-rose-400" : "bg-amber-400"
                    }`}
                  />
                  {version.data?.model ? "Healthy" : version.isError ? "Offline" : "Starting"}
                </span>
              </div>
              <dl className="mt-2.5 space-y-1 text-[11px] text-slate-400">
                <div className="flex justify-between gap-2">
                  <dt>Model</dt>
                  <dd className="font-mono text-slate-200">{version.data?.model?.name ?? "none"}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>API</dt>
                  <dd className="font-mono text-slate-200">{version.data?.api_version ?? "—"}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>Commit</dt>
                  <dd className="font-mono text-slate-200">{version.data?.git_sha ?? "—"}</dd>
                </div>
              </dl>
            </div>
          </div>
        </aside>

        {/* Main Clinical Workspace */}
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="border-b border-slate-200/80 bg-white/90 px-4 py-4 backdrop-blur-xs sm:px-8">
            <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-[11px] font-semibold tracking-wider text-sky-700 uppercase">
                  Clinical Identity Console / {activeNav.id}
                </p>
                <h1 className="mt-0.5 text-xl font-bold tracking-tight text-slate-900">{activeNav.title}</h1>
              </div>
              <div className="hidden flex-wrap items-center gap-1.5 text-[11px] text-slate-500 sm:flex">
                <span className="rounded-md bg-slate-100 px-2 py-1 font-medium text-slate-600">
                  5 Connected Sources: HOSP · CLINIC · PHARM · CLAIMS · TELEHEALTH
                </span>
              </div>
            </div>
          </header>

          <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-8">
            {tab === "Match" && <MatchPage onOpenEntity={openEntity} onNotify={notify} />}
            {tab === "Review" && <ReviewPage onOpenEntity={openEntity} onNotify={notify} />}
            {tab === "Entity" && <EntityPage entityId={entityId} onChange={setEntityId} />}
            {tab === "Metrics" && <MetricsPage />}
          </main>
        </div>
      </div>
      <Toast message={toast} onDismiss={() => setToast(null)} />
    </div>
  );
}
