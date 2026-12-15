import { cva, type VariantProps } from "class-variance-authority";
import { AlertCircle, AlertTriangle, CheckCircle2, CircleDashed, Info, Loader2, MinusCircle, SearchCheck, type LucideIcon } from "lucide-react";
import { useId, type HTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";
import { cn } from "../lib/cn";

/* ---- surfaces -------------------------------------------------------------------------------------------------- */
export function Card({ className, children, ...rest }: HTMLAttributes<HTMLElement>) {
  return (
    <section className={cn("rounded-card border border-line bg-white p-5 shadow-card", className)} {...rest}>
      {children}
    </section>
  );
}

export function CardHeader({ title, description, action, className }: { title: ReactNode; description?: ReactNode; action?: ReactNode; className?: string }) {
  return (
    <div className={cn("mb-4 flex flex-wrap items-start justify-between gap-3", className)}>
      <div>
        <h2 className="text-base font-semibold tracking-tight text-ink-900">{title}</h2>
        {description && <p className="mt-0.5 text-sm text-ink-600">{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function PageHeader({ title, description, actions }: { title: ReactNode; description?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-3xl">
        <h1 className="text-2xl font-semibold tracking-tight text-ink-950 sm:text-[1.7rem]">{title}</h1>
        {description && <p className="mt-1 text-[0.95rem] text-ink-600">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

/* ---- badges ---------------------------------------------------------------------------------------------------- */
const badge = cva("inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap", {
  variants: {
    tone: {
      ok: "bg-ok-bg text-ok-fg",
      warn: "bg-warn-bg text-warn-fg",
      bad: "bg-bad-bg text-bad-fg",
      info: "bg-info-bg text-info-fg",
      neutral: "bg-neutral-bg text-neutral-fg",
      brand: "bg-brand-100 text-brand-800",
      dark: "bg-white/10 text-ink-200 ring-1 ring-white/15",
    },
  },
  defaultVariants: { tone: "neutral" },
});
export type Tone = NonNullable<VariantProps<typeof badge>["tone"]>;

export function Badge({ tone, icon: Icon, className, children }: { tone?: Tone; icon?: LucideIcon; className?: string; children: ReactNode }) {
  return (
    <span className={cn(badge({ tone }), className)}>
      {Icon && <Icon className="size-3.5 shrink-0" aria-hidden />}
      {children}
    </span>
  );
}

const DECISION: Record<"match" | "review" | "no_match", { tone: Tone; label: string; icon: LucideIcon }> = {
  match: { tone: "ok", label: "Match", icon: CheckCircle2 },
  review: { tone: "warn", label: "Needs review", icon: AlertTriangle },
  no_match: { tone: "neutral", label: "No match", icon: MinusCircle },
};
/** The model's decision. Icon and word as well as colour, so it reads the same without colour vision. */
export function DecisionBadge({ decision }: { decision: "match" | "review" | "no_match" }) {
  const d = DECISION[decision];
  return <Badge tone={d.tone} icon={d.icon}>{d.label}</Badge>;
}

/* ---- form controls ----------------------------------------------------------------------------------------------- */
const control =
  "w-full rounded-lg border bg-white px-3 text-sm text-ink-900 placeholder:text-ink-500 transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 disabled:bg-subtle disabled:text-ink-500";
const controlBorder = (invalid?: boolean) => (invalid ? "border-bad-mid" : "border-control hover:border-ink-500");

export function Input({ className, invalid, ...rest }: InputHTMLAttributes<HTMLInputElement> & { invalid?: boolean }) {
  return <input className={cn(control, "h-10", controlBorder(invalid), className)} aria-invalid={invalid || undefined} {...rest} />;
}

export function Select({ className, invalid, children, ...rest }: SelectHTMLAttributes<HTMLSelectElement> & { invalid?: boolean }) {
  return (
    <select className={cn(control, "h-10 pr-8", controlBorder(invalid), className)} aria-invalid={invalid || undefined} {...rest}>
      {children}
    </select>
  );
}

export function Textarea({ className, invalid, ...rest }: TextareaHTMLAttributes<HTMLTextAreaElement> & { invalid?: boolean }) {
  return <textarea className={cn(control, "min-h-24 py-2", controlBorder(invalid), className)} aria-invalid={invalid || undefined} {...rest} />;
}

interface FieldControlProps {
  id: string;
  "aria-describedby"?: string;
  "aria-invalid"?: boolean;
}
/** A label, the control, a hint and an error, wired together with ids so a screen reader reads them with the control. */
export function Field({
  label,
  hint,
  error,
  className,
  children,
}: {
  label: ReactNode;
  hint?: ReactNode;
  error?: ReactNode;
  className?: string;
  children: (props: FieldControlProps) => ReactNode;
}) {
  const id = useId();
  const describedBy = [hint ? `${id}-hint` : null, error ? `${id}-error` : null].filter(Boolean).join(" ") || undefined;
  return (
    <div className={className}>
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-ink-800">
        {label}
      </label>
      {children({ id, "aria-describedby": describedBy, "aria-invalid": error ? true : undefined })}
      {hint && !error && (
        <p id={`${id}-hint`} className="mt-1 text-xs text-ink-600">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} role="alert" className="mt-1 text-xs font-medium text-bad-fg">
          {error}
        </p>
      )}
    </div>
  );
}

/* ---- states ------------------------------------------------------------------------------------------------------ */
export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-md bg-ink-100", className)} aria-hidden />;
}

export function Spinner({ label = "Loading", className }: { label?: string; className?: string }) {
  return (
    <span role="status" className={cn("inline-flex items-center gap-2 text-sm text-ink-600", className)}>
      <Loader2 className="size-4 animate-spin" aria-hidden />
      {label}
    </span>
  );
}

export function EmptyState({ icon: Icon = CircleDashed, title, children, action }: { icon?: LucideIcon; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center rounded-card border border-dashed border-ink-300 bg-white/60 px-6 py-12 text-center">
      <span className="mb-3 grid size-12 place-items-center rounded-full bg-brand-50 text-brand-700">
        <Icon className="size-6" aria-hidden />
      </span>
      <h3 className="font-semibold text-ink-900">{title}</h3>
      {children && <p className="mt-1 max-w-md text-sm text-ink-600">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

/** A request failed: say what, and quote the server's reference so whoever runs it can find the log line. */
export function ErrorNote({ error, className }: { error: unknown; className?: string }) {
  if (!error) return null;
  const message = error instanceof Error ? error.message : String(error);
  const ref = (error as { requestId?: string | null }).requestId;
  return (
    <div role="alert" className={cn("flex gap-2.5 rounded-lg border border-bad-mid/40 bg-bad-bg px-3.5 py-3 text-sm text-bad-fg", className)}>
      <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div>
        <p className="font-medium">{message}</p>
        {ref && <p className="mt-0.5 text-xs opacity-90">Reference {ref}</p>}
      </div>
    </div>
  );
}

export function Notice({ tone = "info", title, children, className }: { tone?: "info" | "warn" | "ok"; title?: string; children: ReactNode; className?: string }) {
  const style = { info: "border-info-mid/30 bg-info-bg text-info-fg", warn: "border-warn-mid/40 bg-warn-bg text-warn-fg", ok: "border-ok-mid/30 bg-ok-bg text-ok-fg" }[tone];
  const Icon = { info: Info, warn: AlertTriangle, ok: SearchCheck }[tone];
  return (
    <div className={cn("flex gap-2.5 rounded-lg border px-3.5 py-3 text-sm", style, className)}>
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div>
        {title && <p className="font-semibold">{title}</p>}
        <div className={title ? "mt-0.5" : undefined}>{children}</div>
      </div>
    </div>
  );
}

/* ---- numbers ----------------------------------------------------------------------------------------------------- */
export function Stat({ label, value, hint, className }: { label: string; value: ReactNode; hint?: ReactNode; className?: string }) {
  return (
    <div className={cn("rounded-xl border border-line bg-white p-4", className)}>
      <p className="text-xs font-medium uppercase tracking-wide text-ink-600">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums tracking-tight text-ink-950">{value}</p>
      {hint && <p className="mt-0.5 text-xs text-ink-600">{hint}</p>}
    </div>
  );
}

export function Kbd({ children }: { children: ReactNode }) {
  return <kbd className="rounded border border-ink-300 bg-white px-1.5 py-px font-mono text-[0.7rem] font-medium text-ink-700">{children}</kbd>;
}
