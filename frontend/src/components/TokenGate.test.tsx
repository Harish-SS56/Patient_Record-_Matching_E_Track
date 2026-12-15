import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api, authEvents, getToken, setToken } from "../api/client";
import TokenGate from "./TokenGate";

afterEach(() => {
  setToken(null);
  vi.unstubAllGlobals();
});

describe("access token", () => {
  it("stays out of the way until the server asks for a token", () => {
    const { container } = render(<TokenGate />);
    expect(container).toBeEmptyDOMElement();
  });

  it("asks for a token after a 401, keeps it for the session and then reloads", async () => {
    const saved = vi.fn();
    render(<TokenGate onSaved={saved} />);
    act(() => authEvents.dispatchEvent(new Event("required")));
    await userEvent.type(screen.getByLabelText(/asks for an access token/), "  s3cret  ");
    await userEvent.click(screen.getByRole("button", { name: "Use token" }));
    expect(getToken()).toBe("s3cret");
    expect(saved).toHaveBeenCalledOnce();
  });

  it("says so when a stored token was refused", () => {
    setToken("old");
    render(<TokenGate />);
    act(() => authEvents.dispatchEvent(new Event("required")));
    expect(screen.getByRole("alert")).toHaveTextContent("not accepted");
  });

  it("sends the stored token with every API call and raises the prompt on a 401", async () => {
    const calls: RequestInit[] = [];
    vi.stubGlobal("fetch", vi.fn(async (_url: string, init: RequestInit) => {
      calls.push(init);
      return new Response(JSON.stringify({ detail: "an access token is required" }), { status: 401 });
    }));
    const raised = vi.fn();
    authEvents.addEventListener("required", raised);
    setToken("abc");
    await expect(api.stats()).rejects.toThrow("an access token is required");
    expect((calls[0].headers as Record<string, string>).Authorization).toBe("Bearer abc");
    expect(raised).toHaveBeenCalledOnce();
    authEvents.removeEventListener("required", raised);
  });
});
