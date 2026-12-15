import { Loader2, ServerCrash } from "lucide-react";
import { useId, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { cn } from "../lib/cn";
import { Button } from "../ui";

/** Two records that become one: the product's mark. Drawn as SVG so it is crisp at any size and takes the text colour. */
export function LogoMark({ className }: { className?: string }) {
  const id = useId();
  return (
    <svg viewBox="0 0 30 24" className={cn("h-6 w-[30px]", className)} aria-hidden fill="none">
      <defs>
        <clipPath id={id}>
          <circle cx="10" cy="12" r="7.5" />
        </clipPath>
      </defs>
      <circle cx="10" cy="12" r="7.5" stroke="currentColor" strokeWidth="2" />
      <circle cx="20" cy="12" r="7.5" stroke="currentColor" strokeWidth="2" />
      <circle cx="20" cy="12" r="7.5" fill="currentColor" clipPath={`url(#${id})`} />
    </svg>
  );
}

export function Logo({ to = "/", tone = "light", className }: { to?: string; tone?: "light" | "dark"; className?: string }) {
  return (
    <Link to={to} className={cn("inline-flex items-center gap-2.5 rounded-md font-semibold tracking-tight", tone === "dark" ? "text-white" : "text-ink-950", className)} aria-label="Linkage home">
      <LogoMark className={tone === "dark" ? "text-brand-300" : "text-brand-600"} />
      <span className="text-lg">Linkage</span>
    </Link>
  );
}

export function FullPageMessage({
  title,
  detail,
  busy,
  action,
  children,
}: {
  title: string;
  detail?: string;
  busy?: boolean;
  action?: { label: string; onClick: () => void };
  children?: ReactNode;
}) {
  return (
    <main className="grid min-h-screen place-items-center bg-canvas px-6">
      <div className="max-w-md text-center" role={busy ? "status" : undefined}>
        <span className="mx-auto mb-4 grid size-14 place-items-center rounded-full bg-white text-brand-700 shadow-card">
          {busy ? <Loader2 className="size-6 animate-spin" aria-hidden /> : <ServerCrash className="size-6" aria-hidden />}
        </span>
        <h1 className="text-xl font-semibold text-ink-950">{title}</h1>
        {detail && <p className="mt-2 text-sm text-ink-600">{detail}</p>}
        {action && (
          <Button className="mt-5" onClick={action.onClick}>
            {action.label}
          </Button>
        )}
        {children}
      </div>
    </main>
  );
}
