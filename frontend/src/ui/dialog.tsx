import * as DialogPrimitive from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "../lib/cn";

export const Dialog = DialogPrimitive.Root;
export const DialogTrigger = DialogPrimitive.Trigger;
export const DialogClose = DialogPrimitive.Close;

/** A modal with a focus trap, Escape to close and a labelled title, all from Radix. `side` makes it a sheet for the mobile menu. */
export function DialogContent({
  title,
  description,
  side,
  className,
  children,
}: {
  title: string;
  description?: string;
  side?: "left";
  className?: string;
  children: ReactNode;
}) {
  return (
    <DialogPrimitive.Portal>
      <DialogPrimitive.Overlay className="fixed inset-0 z-40 animate-fade-in bg-ink-950/55 backdrop-blur-[2px]" />
      <DialogPrimitive.Content
        className={cn(
          "fixed z-50 bg-white shadow-pop animate-fade-in focus:outline-none",
          side === "left"
            ? "inset-y-0 left-0 w-72 max-w-[85vw] overflow-y-auto"
            : "left-1/2 top-1/2 w-[min(32rem,calc(100vw-2rem))] -translate-x-1/2 -translate-y-1/2 rounded-card p-6",
          className,
        )}
      >
        <DialogPrimitive.Title className={side ? "sr-only" : "text-lg font-semibold text-ink-950"}>{title}</DialogPrimitive.Title>
        <DialogPrimitive.Description className={side || !description ? "sr-only" : "mt-1 text-sm text-ink-600"}>{description ?? title}</DialogPrimitive.Description>
        {children}
        <DialogPrimitive.Close className="absolute right-3 top-3 grid size-8 place-items-center rounded-lg text-ink-600 hover:bg-subtle" aria-label="Close">
          <X className="size-4" aria-hidden />
        </DialogPrimitive.Close>
      </DialogPrimitive.Content>
    </DialogPrimitive.Portal>
  );
}
