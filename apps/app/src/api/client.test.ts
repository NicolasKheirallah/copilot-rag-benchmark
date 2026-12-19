import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  api,
  ApiError,
  clearSessionToken,
  hasSessionToken,
  initSessionToken,
  setAuthFailureHandler,
  setSessionToken,
} from "./client";

const TOKEN_KEY = "crab.session.token";

function jsonResponse(status: number, payload: unknown): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => payload,
    text: async () => JSON.stringify(payload),
  } as unknown as Response;
}

describe("local session token handling", () => {
  beforeEach(() => {
    clearSessionToken();
    setAuthFailureHandler(null);
    sessionStorage.clear();
    window.history.replaceState(null, "", "/");
    vi.restoreAllMocks();
  });

  afterEach(() => {
    clearSessionToken();
    setAuthFailureHandler(null);
    vi.unstubAllGlobals();
  });

  it("reads a launch URL token, keeps it only in tab storage, and strips it from the address bar", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, { ok: true }));
    vi.stubGlobal("fetch", fetchMock);
    window.history.replaceState(null, "", "/?token=launch-token&dataset=demo#results");

    expect(initSessionToken()).toBe(true);
    expect(sessionStorage.getItem(TOKEN_KEY)).toBe("launch-token");
    expect(window.location.search).toBe("?dataset=demo");
    expect(window.location.hash).toBe("#results");

    await api.overview();
    const init = fetchMock.mock.calls[0][1] as RequestInit;
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer launch-token");
  });

  it("falls back to an existing stored token when the launch param is empty, and still cleans the URL", async () => {
    sessionStorage.setItem(TOKEN_KEY, "stored-token");
    window.history.replaceState(null, "", "/?token=&x=1");
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, { ok: true }));
    vi.stubGlobal("fetch", fetchMock);

    expect(initSessionToken()).toBe(true);
    expect(window.location.search).toBe("?x=1");
    await api.overview();
    const init = fetchMock.mock.calls[0][1] as RequestInit;
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer stored-token");
  });

  it("clears a rejected token on any 401, notifies the reconnect listener, and stops sending it", async () => {
    const fetchMock = vi.fn().mockResolvedValueOnce(
      jsonResponse(401, {
        ok: false,
        error: { code: "UNAUTHORIZED", message: "The local session token is invalid." },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    setSessionToken("expired-token");
    const onAuthFailure = vi.fn();
    setAuthFailureHandler(onAuthFailure);

    await expect(api.overview()).rejects.toMatchObject({ status: 401, code: "UNAUTHORIZED" });
    expect(onAuthFailure).toHaveBeenCalledTimes(1);
    expect(onAuthFailure.mock.calls[0][0]).toContain("not authorized");
    expect(sessionStorage.getItem(TOKEN_KEY)).toBeNull();
    expect(hasSessionToken()).toBe(false);

    await expect(api.overview()).rejects.toBeInstanceOf(ApiError);
    await expect(api.overview()).rejects.toMatchObject({ status: 401, code: "UNAUTHORIZED" });
    expect(fetchMock).toHaveBeenCalledTimes(1);

    // Pasting a fresh token recovers without any stale cached credential.
    fetchMock.mockResolvedValueOnce(jsonResponse(200, { ok: true, generated_at: "now" }));
    setSessionToken(" fresh-token ");
    expect(sessionStorage.getItem(TOKEN_KEY)).toBe("fresh-token");
    await api.overview();
    const retryInit = fetchMock.mock.calls[1][1] as RequestInit;
    expect((retryInit.headers as Record<string, string>).Authorization).toBe("Bearer fresh-token");
  });

  it("clears the stored token from report downloads as well, and ignores blank replacements", async () => {
    setSessionToken("first-token");
    setSessionToken("   ");
    expect(hasSessionToken()).toBe(false);
    expect(sessionStorage.getItem(TOKEN_KEY)).toBeNull();

    setSessionToken("report-token");
    const onAuthFailure = vi.fn();
    setAuthFailureHandler(onAuthFailure);
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse(401, { ok: false, error: { code: "UNAUTHORIZED", message: "invalid" } }),
    );
    vi.stubGlobal("fetch", fetchMock);
    await expect(api.reportText("run_1", "html")).rejects.toMatchObject({ status: 401 });
    expect(onAuthFailure).toHaveBeenCalledTimes(1);
    expect(sessionStorage.getItem(TOKEN_KEY)).toBeNull();
  });
});
