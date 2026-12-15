import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { api, ApiError, authEvents, getToken, setToken, type AuthConfig, type User } from "../api/client";
import { toast } from "../ui";
import { FullPageMessage } from "./layout-parts";

export interface AuthState {
  /** `loading` until the server has said whether it wants a sign-in; `unreachable` if it never answered. */
  status: "loading" | "ready" | "unreachable";
  config: AuthConfig | null;
  user: User | null;
  error: ApiError | null;
  /** Viewers can read everything; only reviewers and admins may add records or decide pairs. */
  canWrite: boolean;
  /** The server refused a credential this browser was holding: show it on the sign-in page. */
  sessionEnded: boolean;
  login: (username: string, password: string) => Promise<void>;
  /** For servers started with a shared API_TOKEN and no accounts. */
  signInWithToken: (token: string) => Promise<void>;
  logout: () => void;
  retry: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

/** Milliseconds until a JWT expires, read from its payload (not verified: the server checks every request). */
export function msUntilExpiry(token: string | null, now = Date.now()): number | null {
  if (!token) return null;
  try {
    const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    return typeof payload.exp === "number" ? payload.exp * 1000 - now : null;
  } catch {
    return null;      // not a JWT (the shared API token): no expiry to schedule
  }
}

const OPEN_USER: User = { username: "guest", role: "admin", display_name: "Open access" };

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<AuthState["status"]>("loading");
  const [config, setConfig] = useState<AuthConfig | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [sessionEnded, setSessionEnded] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const expiry = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  const forget = useCallback(
    (ended: boolean) => {
      setToken(null);
      setUser(null);
      setSessionEnded(ended);
      queryClient.clear();
    },
    [queryClient],
  );

  // Ask the server how it is set up, then see whether the token this tab holds is still good.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const cfg = await api.authConfig();
        if (cancelled) return;
        setConfig(cfg);
        let current: User | null = null;
        if (!cfg.login_required) {
          current = await api.me().catch(() => OPEN_USER);
        } else if (getToken()) {
          current = await api.me().catch((e) => {
            if (e instanceof ApiError && e.status === 401) setToken(null);
            return null;
          });
        }
        if (cancelled) return;
        setUser(current);
        setError(null);
        setStatus("ready");
      } catch (e) {
        if (cancelled) return;
        setError(e instanceof ApiError ? e : new ApiError(0, String(e), null, "network"));
        setStatus("unreachable");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  // A 401 anywhere means the credential is gone (expired, or the account was disabled): drop it and go back to sign-in.
  useEffect(() => {
    const onUnauthorized = (e: Event) => {
      if ((e as CustomEvent<{ hadToken: boolean }>).detail?.hadToken) toast.error("Your session has ended. Sign in again.");
      forget(true);
    };
    authEvents.addEventListener("unauthorized", onUnauthorized);
    return () => authEvents.removeEventListener("unauthorized", onUnauthorized);
  }, [forget]);

  // Sign out by itself when the token runs out, instead of failing on the next click.
  useEffect(() => {
    clearTimeout(expiry.current);
    const left = user && config?.login_required ? msUntilExpiry(getToken()) : null;
    if (left !== null) {
      expiry.current = setTimeout(() => {
        toast.error("Your session has expired. Sign in again.");
        forget(true);
      }, Math.max(0, Math.min(left, 2 ** 31 - 1)));
    }
    return () => clearTimeout(expiry.current);
  }, [user, config, forget]);

  const login = useCallback(async (username: string, password: string) => {
    const res = await api.login(username.trim(), password);
    setToken(res.access_token);
    setSessionEnded(false);
    setUser(res.user);
  }, []);

  const signInWithToken = useCallback(async (token: string) => {
    setToken(token.trim());
    try {
      const me = await api.me();
      setSessionEnded(false);
      setUser(me);
    } catch (e) {
      setToken(null);
      throw e;
    }
  }, []);

  const logout = useCallback(() => forget(false), [forget]);
  const retry = useCallback(() => {
    setStatus("loading");
    setAttempt((n) => n + 1);
  }, []);

  const value = useMemo<AuthState>(
    () => ({ status, config, user, error, sessionEnded, canWrite: !!user && user.role !== "viewer", login, signInWithToken, logout, retry }),
    [status, config, user, error, sessionEnded, login, signInWithToken, logout, retry],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/** Everything under /app needs a signed-in user when the server asks for sign-in; with an open server it just lets you in. */
export function RequireAuth() {
  const { status, config, user, error, retry } = useAuth();
  const location = useLocation();
  if (status === "loading") return <FullPageMessage busy title="Connecting to the server…" />;
  if (status === "unreachable")
    return <FullPageMessage title="The server is not reachable" detail={error?.message} action={{ label: "Try again", onClick: retry }} />;
  if (config?.login_required && !user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <Outlet />;
}
