import { useEffect, useState } from "react";
import { authEvents, getToken, setToken } from "../api/client";
import { Card } from "./ui";

/** Appears only when the server answers 401 (it was started with API_TOKEN). One shared token, kept for this browser session. */
export default function TokenGate({ onSaved = () => window.location.reload() }: { onSaved?: () => void }) {
  const [needed, setNeeded] = useState(false);
  const [rejected, setRejected] = useState(false);
  const [value, setValue] = useState("");

  useEffect(() => {
    const show = () => {
      setRejected(!!getToken());           // a token was sent and refused
      setNeeded(true);
    };
    authEvents.addEventListener("required", show);
    return () => authEvents.removeEventListener("required", show);
  }, []);

  if (!needed) return null;
  return (
    <Card className="mb-4 border-amber-300 bg-amber-50">
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          setToken(value.trim() || null);
          onSaved();
        }}
      >
        <div className="grow">
          <label htmlFor="api-token" className="block text-sm font-medium text-amber-900">
            This server asks for an access token
          </label>
          {rejected && (
            <p role="alert" className="text-xs text-red-800">
              The token was not accepted. Check it and try again.
            </p>
          )}
          <input
            id="api-token"
            type="password"
            autoComplete="off"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm"
          />
        </div>
        <button type="submit" className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">
          Use token
        </button>
      </form>
    </Card>
  );
}
