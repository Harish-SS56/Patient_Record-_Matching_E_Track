import { Compass } from "lucide-react";
import { isRouteErrorResponse, useRouteError } from "react-router-dom";
import { ButtonLink } from "../ui";

export default function NotFound() {
  return (
    <main className="grid min-h-screen place-items-center bg-canvas px-6">
      <div className="max-w-md text-center">
        <span className="mx-auto mb-4 grid size-14 place-items-center rounded-full bg-white text-brand-700 shadow-card">
          <Compass className="size-6" aria-hidden />
        </span>
        <h1 className="text-2xl font-semibold text-ink-950">That page does not exist</h1>
        <p className="mt-2 text-sm text-ink-600">The address may be mistyped, or the page was moved.</p>
        <div className="mt-6 flex justify-center gap-3">
          <ButtonLink to="/">Home</ButtonLink>
          <ButtonLink to="/app" variant="secondary">Open the console</ButtonLink>
        </div>
      </div>
    </main>
  );
}

/** Shown by the router when a page throws while rendering: a plain message and a way back, never a blank screen. */
export function RouteError() {
  const error = useRouteError();
  const detail = isRouteErrorResponse(error) ? `${error.status} ${error.statusText}` : error instanceof Error ? error.message : "Something went wrong.";
  return (
    <main className="grid min-h-screen place-items-center bg-canvas px-6" role="alert">
      <div className="max-w-md text-center">
        <h1 className="text-2xl font-semibold text-ink-950">This page hit a problem</h1>
        <p className="mt-2 text-sm text-ink-600">{detail}</p>
        <div className="mt-6 flex justify-center gap-3">
          <ButtonLink to="/app">Back to the console</ButtonLink>
          <ButtonLink to="/" variant="secondary">Home</ButtonLink>
        </div>
      </div>
    </main>
  );
}
