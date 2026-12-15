import { cva, type VariantProps } from "class-variance-authority";
import { Loader2 } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link, type LinkProps } from "react-router-dom";
import { cn } from "../lib/cn";

export const buttonStyles = cva(
  "inline-flex shrink-0 items-center justify-center gap-2 rounded-lg font-medium transition-colors select-none disabled:pointer-events-none disabled:opacity-50 aria-disabled:pointer-events-none aria-disabled:opacity-50",
  {
    variants: {
      variant: {
        primary: "bg-brand-700 text-white shadow-sm hover:bg-brand-800 active:bg-brand-900",
        secondary: "border border-control bg-white text-ink-900 hover:bg-subtle active:bg-ink-100",
        soft: "bg-brand-100 text-brand-800 hover:bg-brand-200",
        ghost: "text-ink-700 hover:bg-subtle active:bg-ink-100",
        danger: "bg-bad-fg text-white hover:brightness-90 active:brightness-75",
        success: "bg-ok-fg text-white hover:brightness-90 active:brightness-75",
        onDark: "bg-white text-ink-950 hover:bg-brand-100",
        outlineOnDark: "border border-white/40 text-white hover:bg-white/10",
      },
      size: { sm: "h-8 px-3 text-sm", md: "h-10 px-4 text-sm", lg: "h-12 px-6 text-base", icon: "h-9 w-9" },
    },
    defaultVariants: { variant: "primary", size: "md" },
  },
);

type Styles = VariantProps<typeof buttonStyles>;

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement>, Styles {
  loading?: boolean;
  icon?: ReactNode;
}

export function Button({ className, variant, size, loading, icon, children, disabled, type = "button", ...rest }: ButtonProps) {
  return (
    <button
      type={type}
      className={cn(buttonStyles({ variant, size }), className)}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...rest}
    >
      {loading ? <Loader2 className="size-4 animate-spin" aria-hidden /> : icon}
      {children}
    </button>
  );
}

export function ButtonLink({ className, variant, size, icon, children, ...rest }: LinkProps & Styles & { icon?: ReactNode }) {
  return (
    <Link className={cn(buttonStyles({ variant, size }), className)} {...rest}>
      {icon}
      {children}
    </Link>
  );
}
