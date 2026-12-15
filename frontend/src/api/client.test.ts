import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, api, apiUrl, authEvents, chatStream, getToken, setToken, type ChatEvent } from "./client";

const json = (body: unknown, init: ResponseInit = {}) =>
  new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" }, ...init });

let fetchMock: ReturnType<typeof vi.fn>;
beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  sessionStorage.clear();
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

const sentHeaders = () => (fetchMock.mock.calls[0][1] as RequestInit).headers as Record<string, string>;

describe("addresses", () => {
  it("call the same origin by default", () => {
    expect(apiUrl("/v1/stats")).toBe("/v1/stats");
  });

  it("use VITE_API_BASE when the UI is hosted apart from the API, without a doubled slash", async () => {
    vi.stubEnv("VITE_API_BASE", "https://api.example.org/");
    vi.resetModules();
    const fresh = await import("./client");
    expect(fresh.apiUrl("/v1/stats")).toBe("https://api.example.org/v1/stats");
    vi.unstubAllEnvs();
  });
});

describe("credentials", () => {
  it("sends the stored token as a bearer credential", async () => {
    setToken("abc.def.ghi");
    fetchMock.mockResolvedValue(json({ records: 1 }));
    await api.stats();
    expect(sentHeaders().Authorization).toBe("Bearer abc.def.ghi");
  });

  it("sends nothing when signed out, and never sends one with the sign-in call itself", async () => {
    fetchMock.mockImplementation(() => Promise.resolve(json({ login_required: true })));   // a fresh Response per call: a body can be read once
    await api.stats();
    expect(sentHeaders().Authorization).toBeUndefined();
    setToken("stale");
    await api.authConfig();
    expect((fetchMock.mock.calls[1][1] as RequestInit).headers).not.toHaveProperty("Authorization");
  });

  it("keeps the token in this tab's session only", () => {
    setToken("t");
    expect(sessionStorage.getItem("api_token")).toBe("t");
    expect(localStorage.getItem("api_token")).toBeNull();
    setToken(null);
    expect(getToken()).toBeNull();
  });
});

describe("a 401", () => {
  const listen = () => {
    const seen: boolean[] = [];
    const on = (e: Event) => seen.push((e as CustomEvent<{ hadToken: boolean }>).detail.hadToken);
    authEvents.addEventListener("unauthorized", on);
    return { seen, stop: () => authEvents.removeEventListener("unauthorized", on) };
  };

  it("announces that the session ended when a request made with a token is refused", async () => {
    setToken("expired");
    const l = listen();
    fetchMock.mockResolvedValue(json({ detail: "token expired" }, { status: 401 }));
    await expect(api.stats()).rejects.toMatchObject({ status: 401, message: "token expired" });
    expect(l.seen).toEqual([true]);
    l.stop();
  });

  it("does not announce it for a wrong password, which is an ordinary answer to the sign-in form", async () => {
    const l = listen();
    fetchMock.mockResolvedValue(json({ detail: "incorrect username or password" }, { status: 401 }));
    await expect(api.login("a", "b")).rejects.toMatchObject({ status: 401 });
    expect(l.seen).toEqual([]);
    l.stop();
  });
});

describe("errors explain themselves", () => {
  it("carry the server's message and the request reference to quote", async () => {
    fetchMock.mockResolvedValue(json({ detail: "internal error" }, { status: 500, headers: { "Content-Type": "application/json", "X-Request-ID": "req-123" } }));
    const err = await api.stats().catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 500, message: "internal error", requestId: "req-123", kind: "http" });
  });

  it("turn a validation list into readable text with the field name", async () => {
    fetchMock.mockResolvedValue(json({ detail: [{ loc: ["body", "record", "dob"], msg: "Input should be a valid date" }] }, { status: 422 }));
    const err = await api.stats().catch((e) => e);
    expect(err.message).toBe("record.dob: Input should be a valid date");
  });

  it("say when to try again after a rate limit", async () => {
    fetchMock.mockResolvedValue(json({ detail: "too many requests" }, { status: 429, headers: { "Content-Type": "application/json", "Retry-After": "120" } }));
    const err = await api.stats().catch((e) => e);
    expect(err.message).toContain("try again in 2 min");
  });

  it("separate an unreachable server from a slow one", async () => {
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    expect(await api.stats().catch((e) => e)).toMatchObject({ kind: "network", status: 0 });

    vi.useFakeTimers();
    fetchMock.mockImplementation((_url: string, init: RequestInit) => new Promise((_res, rej) => init.signal!.addEventListener("abort", () => rej(new DOMException("aborted", "AbortError")))));
    const pending = api.stats().catch((e) => e);
    await vi.advanceTimersByTimeAsync(31_000);
    expect(await pending).toMatchObject({ kind: "timeout" });
  });

  it("let a caller's own cancellation through as an abort, not an error to show", async () => {
    const controller = new AbortController();
    fetchMock.mockImplementation((_url: string, init: RequestInit) => new Promise((_res, rej) => init.signal!.addEventListener("abort", () => rej(new DOMException("aborted", "AbortError")))));
    const pending = chatStream([{ role: "user", content: "hi" }], () => {}, controller.signal).catch((e) => e);
    controller.abort();
    expect(((await pending) as Error).name).toBe("AbortError");
  });
});

describe("chat streaming", () => {
  it("parses server-sent events even when a chunk ends in the middle of one", async () => {
    const enc = new TextEncoder();
    const parts = ['data: {"type":"text","delta":"Hel', 'lo"}\n\ndata: {"type":"text","delta":" there"}\n\n', 'data: {"type":"done","usage":{"input_tokens":1,"output_tokens":2,"tool_calls":0},"model":"m"}\n\n'];
    const body = new ReadableStream({ start(c) { parts.forEach((p) => c.enqueue(enc.encode(p))); c.close(); } });
    fetchMock.mockResolvedValue(new Response(body, { status: 200 }));
    const events: ChatEvent[] = [];
    await chatStream([{ role: "user", content: "hi" }], (e) => events.push(e));
    expect(events.map((e) => e.type)).toEqual(["text", "text", "done"]);
    expect(events.filter((e): e is Extract<ChatEvent, { type: "text" }> => e.type === "text").map((e) => e.delta).join("")).toBe("Hello there");
  });
});
