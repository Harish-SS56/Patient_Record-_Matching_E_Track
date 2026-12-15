import { Toaster as Sonner, toast } from "sonner";

export { toast };

/** Brief confirmations ("Saved") and non-blocking errors. Anything the user must act on stays inline, never in a toast. */
export function Toaster() {
  return (
    <Sonner
      position="bottom-right"
      closeButton
      toastOptions={{
        classNames: {
          toast: "!rounded-xl !border !border-line !bg-white !text-ink-900 !shadow-pop !font-sans",
          description: "!text-ink-600",
          success: "[&_[data-icon]]:!text-ok-fg",
          error: "[&_[data-icon]]:!text-bad-fg",
        },
      }}
    />
  );
}
