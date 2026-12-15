import { ArrowLeft, Eye, EyeOff, KeyRound, LockKeyhole, ShieldCheck, UserRoundCheck } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { ApiError } from "../api/client";
import { useAuth } from "../app/auth";
import { Logo } from "../app/layout-parts";
import { Button, ErrorNote, Field, Input, Notice, Spinner } from "../ui";

/** Only paths inside the app are honoured after sign-in, so a crafted link cannot send someone elsewhere. */
export const safeDestination = (from: unknown): string => (typeof from === "string" && /^\/app(\/|$|\?)/.test(from) ? from : "/app");

const POINTS = [
  { icon: UserRoundCheck, text: "A person decides every uncertain pair. The model and the AI assistant only advise." },
  { icon: ShieldCheck, text: "Every decision is attributed to the signed-in reviewer and kept in the entity history." },
  { icon: LockKeyhole, text: "Roles: viewers can look, reviewers and admins can change links." },
];

export default function LoginPage() {
  const auth = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const destination = safeDestination((location.state as { from?: string } | null)?.from);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [token, setToken] = useState("");
  const [show, setShow] = useState(false);
  const [useToken, setUseToken] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  if (auth.status === "loading") return <main className="grid min-h-screen place-items-center"><Spinner label="Connecting to the server…" /></main>;
  if (auth.status === "unreachable")
    return (
      <main className="grid min-h-screen place-items-center px-6">
        <div className="max-w-md space-y-4 text-center">
          <h1 className="text-xl font-semibold">The server is not reachable</h1>
          <ErrorNote error={auth.error} />
          <Button onClick={auth.retry}>Try again</Button>
        </div>
      </main>
    );
  if (auth.user || !auth.config?.login_required) return <Navigate to={destination} replace />;

  const { login_enabled: accounts, api_key_accepted: sharedToken } = auth.config;
  const tokenMode = (!accounts && sharedToken) || useToken;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (tokenMode) await auth.signInWithToken(token);
      else await auth.login(username, password);
      navigate(destination, { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err : new ApiError(0, "Sign-in failed. Try again."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.05fr_1fr]">
      <aside className="on-dark bg-grid relative hidden flex-col justify-between overflow-hidden bg-ink-950 p-12 text-white lg:flex">
        <div className="pointer-events-none absolute -left-24 top-1/3 size-96 rounded-full bg-brand-600/30 blur-3xl" aria-hidden />
        <Logo tone="dark" />
        <div className="relative max-w-md">
          <h2 className="text-3xl font-semibold leading-tight tracking-tight">Review the uncertain ones. Trust the rest.</h2>
          <ul className="mt-8 space-y-5">
            {POINTS.map(({ icon: Icon, text }) => (
              <li key={text} className="flex gap-3 text-[0.95rem] text-ink-200">
                <Icon className="mt-0.5 size-5 shrink-0 text-brand-300" aria-hidden />
                {text}
              </li>
            ))}
          </ul>
        </div>
        <p className="relative text-xs text-ink-300">Synthetic data only. No real patient information is stored or sent to any AI service.</p>
      </aside>

      <main className="flex flex-col justify-center px-6 py-12 sm:px-12">
        <div className="mx-auto w-full max-w-sm">
          <Link to="/" className="mb-8 inline-flex items-center gap-1.5 text-sm text-ink-600 hover:text-ink-900">
            <ArrowLeft className="size-4" aria-hidden /> Back to home
          </Link>
          <h1 className="text-2xl font-semibold tracking-tight text-ink-950">{tokenMode ? "Enter the access token" : "Sign in"}</h1>
          <p className="mt-1.5 text-sm text-ink-600">
            {tokenMode ? "This server is protected by a shared access token. Ask whoever runs it." : "Use the account you were given for this system."}
          </p>

          {auth.sessionEnded && <Notice tone="warn" className="mt-5">Your session ended. Sign in again to continue.</Notice>}

          <form onSubmit={submit} className="mt-6 space-y-4" noValidate>
            {tokenMode ? (
              <Field label="Access token">
                {(p) => (
                  <Input {...p} type="password" autoComplete="off" autoFocus required value={token} onChange={(e) => setToken(e.target.value)} />
                )}
              </Field>
            ) : (
              <>
                <Field label="Username">
                  {(p) => (
                    <Input {...p} autoComplete="username" autoCapitalize="none" spellCheck={false} autoFocus required value={username} onChange={(e) => setUsername(e.target.value)} />
                  )}
                </Field>
                <Field label="Password">
                  {(p) => (
                    <div className="relative">
                      <Input {...p} type={show ? "text" : "password"} autoComplete="current-password" required className="pr-11" value={password} onChange={(e) => setPassword(e.target.value)} />
                      <button
                        type="button"
                        onClick={() => setShow((s) => !s)}
                        aria-pressed={show}
                        aria-label={show ? "Hide password" : "Show password"}
                        className="absolute right-1.5 top-1/2 grid size-8 -translate-y-1/2 place-items-center rounded-md text-ink-600 hover:bg-subtle"
                      >
                        {show ? <EyeOff className="size-4" aria-hidden /> : <Eye className="size-4" aria-hidden />}
                      </button>
                    </div>
                  )}
                </Field>
              </>
            )}
            <ErrorNote error={error} />
            <Button type="submit" size="lg" className="w-full" loading={busy} disabled={tokenMode ? !token.trim() : !username.trim() || !password}>
              {busy ? "Signing in…" : tokenMode ? "Continue" : "Sign in"}
            </Button>
          </form>

          {accounts && sharedToken && (
            <button type="button" className="mt-5 inline-flex items-center gap-1.5 text-sm font-medium text-brand-700 hover:underline" onClick={() => { setUseToken((v) => !v); setError(null); }}>
              <KeyRound className="size-4" aria-hidden />
              {useToken ? "Use my account instead" : "Use a shared access token instead"}
            </button>
          )}
        </div>
      </main>
    </div>
  );
}
