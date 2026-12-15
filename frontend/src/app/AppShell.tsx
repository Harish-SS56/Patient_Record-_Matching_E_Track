import { useQuery } from "@tanstack/react-query";
import { Activity, ClipboardCheck, LogOut, Menu, MessageSquareText, Network, ScanSearch, Sparkles, type LucideIcon } from "lucide-react";
import { useState, type FormEvent } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { cn } from "../lib/cn";
import { Badge, Button, Dialog, DialogContent, DialogTrigger, Input, Tooltip } from "../ui";
import { useAuth } from "./auth";
import { Logo } from "./layout-parts";

const NAV: { to: string; label: string; icon: LucideIcon; end?: boolean }[] = [
  { to: "/app", label: "Find a patient", icon: ScanSearch, end: true },
  { to: "/app/review", label: "Review queue", icon: ClipboardCheck },
  { to: "/app/entities", label: "Entities", icon: Network },
  { to: "/app/assistant", label: "Assistant", icon: MessageSquareText },
  { to: "/app/metrics", label: "Metrics", icon: Activity },
];

function NavItems({ onNavigate }: { onNavigate?: () => void }) {
  const stats = useQuery({ queryKey: ["stats"], queryFn: api.stats, staleTime: 30_000 });
  const backlog = stats.data?.review.backlog;
  return (
    <nav aria-label="Main" className="space-y-1">
      {NAV.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          onClick={onNavigate}
          className={({ isActive }) =>
            cn(
              "group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
              isActive ? "bg-brand-100 text-brand-900" : "text-ink-700 hover:bg-subtle hover:text-ink-950",
            )
          }
        >
          <Icon className="size-[1.15rem] shrink-0" aria-hidden />
          <span className="flex-1">{label}</span>
          {to === "/app/review" && typeof backlog === "number" && backlog > 0 && (
            <span className="rounded-full bg-warn-bg px-2 py-0.5 text-xs font-semibold tabular-nums text-warn-fg" aria-label={`${backlog} pairs waiting`}>
              {backlog > 999 ? "999+" : backlog}
            </span>
          )}
        </NavLink>
      ))}
    </nav>
  );
}

function UserBlock({ onDone }: { onDone?: () => void }) {
  const { user, config, logout } = useAuth();
  const navigate = useNavigate();
  if (!user) return null;
  const open = !config?.login_required;
  return (
    <div className="border-t border-line pt-4">
      <div className="flex items-center gap-3">
        <span className="grid size-9 shrink-0 place-items-center rounded-full bg-brand-100 text-sm font-semibold uppercase text-brand-800" aria-hidden>
          {(user.display_name || user.username).slice(0, 1)}
        </span>
        <div className="min-w-0">
          <p className="truncate text-sm font-medium text-ink-900">{user.display_name || user.username}</p>
          <p className="text-xs text-ink-600">{open ? "Open access (demo)" : `Signed in as ${user.role}`}</p>
        </div>
      </div>
      {!open && (
        <Button
          variant="ghost"
          size="sm"
          className="mt-3 w-full justify-start"
          icon={<LogOut className="size-4" aria-hidden />}
          onClick={() => {
            logout();
            onDone?.();
            navigate("/login", { replace: true });
          }}
        >
          Sign out
        </Button>
      )}
    </div>
  );
}

function SidebarBody({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col gap-6 p-5">
      <Logo to="/app" />
      <div className="flex-1">
        <NavItems onNavigate={onNavigate} />
      </div>
      <UserBlock onDone={onNavigate} />
    </div>
  );
}

/** The model and the AI provider chain, small and always visible: a reviewer should know what is scoring and what is advising. */
function StatusChips() {
  const version = useQuery({ queryKey: ["version"], queryFn: api.version, staleTime: 5 * 60_000 });
  const ai = useQuery({ queryKey: ["assistant-status"], queryFn: api.assistantStatus, staleTime: 60_000 });
  const chain = ai.data?.providers ?? [];
  const active = chain.find((p) => p.cooling_down_seconds === 0) ?? chain[0];
  return (
    <div className="flex flex-wrap items-center justify-end gap-2">
      {ai.data && (
        <Tooltip
          label={
            ai.data.enabled ? (
              <ul className="space-y-0.5">
                <li className="font-medium">AI second opinions use, in order:</li>
                {chain.map((p) => (
                  <li key={p.name}>
                    {p.label} · {p.model}
                    {p.cooling_down_seconds > 0 && ` (resting ${p.cooling_down_seconds}s)`}
                  </li>
                ))}
              </ul>
            ) : (
              "No AI provider key is set on the server. Matching and review work the same without it."
            )
          }
        >
          <span tabIndex={0}>
            <Badge tone={ai.data.enabled ? "info" : "neutral"} icon={Sparkles}>
              {ai.data.enabled ? `AI on${active ? ` · ${active.label}` : ""}` : "AI off"}
            </Badge>
          </span>
        </Tooltip>
      )}
      {version.data ? (
        <Tooltip label={`API ${version.data.api_version} · commit ${version.data.git_sha}`}>
          <span tabIndex={0}>
            <Badge tone="neutral">Model {version.data.model?.name ?? "none"}</Badge>
          </span>
        </Tooltip>
      ) : version.isError ? (
        <Badge tone="bad">API unreachable</Badge>
      ) : null}
    </div>
  );
}

function EntityJump() {
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const n = Number(text);
    if (Number.isInteger(n) && n > 0) {
      navigate(`/app/entities/${n}`);
      setText("");
    }
  };
  return (
    <form onSubmit={submit} className="hidden items-center gap-2 md:flex" role="search" aria-label="Open an entity">
      <label htmlFor="jump" className="sr-only">
        Entity number
      </label>
      <Input id="jump" inputMode="numeric" placeholder="Go to entity #" value={text} onChange={(e) => setText(e.target.value.replace(/\D/g, ""))} className="h-9 w-40" />
    </form>
  );
}

export default function AppShell() {
  const [open, setOpen] = useState(false);
  return (
    <div className="min-h-screen lg:pl-64">
      <a href="#main" className="skip-link">
        Skip to content
      </a>
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 border-r border-line bg-white lg:block">
        <SidebarBody />
      </aside>
      <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-line bg-white/90 px-4 backdrop-blur sm:px-6">
        <Dialog open={open} onOpenChange={setOpen}>
          <DialogTrigger asChild>
            <Button variant="ghost" size="icon" className="lg:hidden" aria-label="Open the menu">
              <Menu className="size-5" aria-hidden />
            </Button>
          </DialogTrigger>
          <DialogContent title="Menu" side="left">
            <SidebarBody onNavigate={() => setOpen(false)} />
          </DialogContent>
        </Dialog>
        <div className="lg:hidden">
          <Logo to="/app" />
        </div>
        <div className="ml-auto flex items-center gap-4">
          <EntityJump />
          <div className="hidden sm:block">
            <StatusChips />
          </div>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-6xl px-4 py-8 sm:px-6" tabIndex={-1}>
        <Outlet />
      </main>
    </div>
  );
}
