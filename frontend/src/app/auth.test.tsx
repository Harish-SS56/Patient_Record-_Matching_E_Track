import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { RouterProvider } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setToken } from "../api/client";
import { safeDestination } from "../pages/LoginPage";
import { TooltipProvider } from "../ui";
import { AuthProvider, msUntilExpiry } from "./auth";
import { createTestRouter } from "./router";

/** A small stand-in for the API: sign-in settings, one account, and empty answers for everything else. */
function fakeServer(opts: { loginRequired: boolean; role?: "viewer" | "reviewer" | "admin" }) {
  const role = opts.role ?? "reviewer";
  const user = { username: "rita", role, display_name: "Rita Reviewer" };
  const reply = (body: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
  return vi.fn((url: string, init?: RequestInit) => {
    const path = String(url);
    const auth = (init?.headers as Record<string, string> | undefined)?.Authorization;
    if (path === "/v1/auth/config") return reply({ login_required: opts.loginRequired, login_enabled: true, api_key_accepted: false });
    if (path === "/v1/auth/login") {
      const body = JSON.parse(String(init?.body));
      return body.password === "correct horse" ? reply({ access_token: "tok.en.value", token_type: "bearer", expires_in: 3600, user }) : reply({ detail: "Incorrect username or password" }, 401);
    }
    if (path === "/v1/auth/me") return auth === "Bearer tok.en.value" || !opts.loginRequired ? reply(user) : reply({ detail: "not signed in" }, 401);
    if (path === "/v1/stats") return reply({ records: 10, entities: 5, records_linked: 10, sources: [], entity_sizes: [], link_kinds: {}, review: { backlog: 3, decisions: {}, band: [0.3, 0.9] }, assistant: { suggestions: 0, decided_by_human_too: 0, agreed: 0 }, model: null, thresholds: null });
    if (path === "/v1/assistant/status") return reply({ enabled: false, provider: null, providers: [], copilot_model: "", agent_model: "", doc_chunks: 0, tools: [], rate_limit_per_minute: 20 });
    if (path === "/version") return reply({ api_version: "1", git_sha: "abc", model: null, thresholds: null });
    return reply({ detail: "not found" }, 404);
  });
}

function renderAt(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <AuthProvider>
        <TooltipProvider>
          <RouterProvider router={createTestRouter(path)} />
        </TooltipProvider>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

beforeEach(() => sessionStorage.clear());
afterEach(() => vi.unstubAllGlobals());

describe("sign-in is required", () => {
  beforeEach(() => vi.stubGlobal("fetch", fakeServer({ loginRequired: true })));

  it("sends someone without a session from the app to the sign-in page", async () => {
    renderAt("/app/review");
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  });

  it("refuses a wrong password with a message and stays on the form", async () => {
    renderAt("/login");
    await userEvent.type(await screen.findByLabelText("Username"), "rita");
    await userEvent.type(screen.getByLabelText("Password"), "wrong");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect username or password");
    expect(screen.getByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  });

  it("signs in, keeps the token for this tab, and shows the app with the user's name", async () => {
    renderAt("/login");
    await userEvent.type(await screen.findByLabelText("Username"), "rita");
    await userEvent.type(screen.getByLabelText("Password"), "correct horse");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("heading", { name: "Find a patient" })).toBeInTheDocument();
    expect(sessionStorage.getItem("api_token")).toBe("tok.en.value");
    expect((await screen.findAllByText("Rita Reviewer")).length).toBeGreaterThan(0);
  });

  it("lets someone with a valid session straight in, and signs them out on request", async () => {
    setToken("tok.en.value");
    renderAt("/app");
    expect(await screen.findByRole("heading", { name: "Find a patient" })).toBeInTheDocument();
    await userEvent.click(screen.getAllByRole("button", { name: /sign out/i })[0]);
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(sessionStorage.getItem("api_token")).toBeNull();
  });

  it("drops a token the server no longer accepts instead of showing a broken app", async () => {
    setToken("an-old-token");
    renderAt("/app");
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(sessionStorage.getItem("api_token")).toBeNull();
  });

  it("does not let a viewer add records", async () => {
    vi.stubGlobal("fetch", fakeServer({ loginRequired: true, role: "viewer" }));
    setToken("tok.en.value");
    renderAt("/app");
    const add = await screen.findByRole("button", { name: /Add as new record/ });
    await waitFor(() => expect(add).toBeDisabled());
  });
});

describe("an open server", () => {
  beforeEach(() => vi.stubGlobal("fetch", fakeServer({ loginRequired: false })));

  it("shows the app without asking anyone to sign in", async () => {
    renderAt("/app");
    expect(await screen.findByRole("heading", { name: "Find a patient" })).toBeInTheDocument();
  });

  it("sends the sign-in page on to the app", async () => {
    renderAt("/login");
    expect(await screen.findByRole("heading", { name: "Find a patient" })).toBeInTheDocument();
  });
});

describe("the public pages", () => {
  beforeEach(() => vi.stubGlobal("fetch", fakeServer({ loginRequired: true })));

  it("show the landing page without a session, with a way in", async () => {
    renderAt("/");
    expect(await screen.findByRole("heading", { level: 1, name: /One patient, many records/ })).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "Sign in" }).length).toBeGreaterThan(0);
  });

  it("say so for an address that does not exist", async () => {
    renderAt("/no/such/page");
    expect(await screen.findByRole("heading", { name: /does not exist/ })).toBeInTheDocument();
  });
});

describe("safeDestination", () => {
  it("only follows paths inside the app after sign-in", () => {
    expect(safeDestination("/app/review")).toBe("/app/review");
    expect(safeDestination("/app")).toBe("/app");
    expect(safeDestination("/app?x=1")).toBe("/app?x=1");
    for (const bad of ["https://evil.example", "//evil.example", "/login", "/application", "javascript:alert(1)", undefined, null, 42]) {
      expect(safeDestination(bad)).toBe("/app");
    }
  });
});

describe("msUntilExpiry", () => {
  const jwt = (exp: number) => `x.${btoa(JSON.stringify({ exp }))}.y`;

  it("counts down to the token's own expiry time", () => {
    expect(msUntilExpiry(jwt(1_000), 400_000)).toBe(600_000);
    expect(msUntilExpiry(jwt(1_000), 1_500_000)).toBeLessThan(0);
  });

  it("has no expiry to schedule for a shared access token or for no token", () => {
    expect(msUntilExpiry("plain-shared-token")).toBeNull();
    expect(msUntilExpiry(null)).toBeNull();
  });
});
