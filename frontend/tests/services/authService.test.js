import { afterEach, describe, expect, it, vi } from "vitest";

import { AuthError, login, logout, refresh } from "../../src/services/authService";

const TOKENS = { access_token: "a1", refresh_token: "r1", expires_in: 900 };

function mockFetch(response) {
  const fn = vi.fn().mockResolvedValue(response);
  vi.stubGlobal("fetch", fn);
  return fn;
}

function jsonResponse(status, data) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("login", () => {
  it("posts email and password and returns the tokens", async () => {
    const fetchMock = mockFetch(jsonResponse(200, TOKENS));

    const result = await login("admin@example.com", "secret");

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith("/api/auth/login")).toBe(true);
    expect(options.method).toBe("POST");
    expect(JSON.parse(options.body)).toEqual({
      email: "admin@example.com",
      password: "secret",
    });
    expect(result).toEqual(TOKENS);
  });

  it("throws an AuthError with the backend message on 401", async () => {
    mockFetch(jsonResponse(401, { detail: "Invalid email or password" }));

    const error = await login("a@b.c", "wrong").catch((e) => e);

    expect(error).toBeInstanceOf(AuthError);
    expect(error.status).toBe(401);
    expect(error.message).toBe("Invalid email or password");
  });

  it("uses a generic message when the error body is not JSON", async () => {
    mockFetch(new Response("Bad gateway", { status: 502 }));

    const error = await login("a@b.c", "x").catch((e) => e);

    expect(error.status).toBe(502);
    expect(error.message).toBe("Request failed");
  });

  it("reports status 0 when the gateway is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("failed")));

    const error = await login("a@b.c", "x").catch((e) => e);

    expect(error).toBeInstanceOf(AuthError);
    expect(error.status).toBe(0);
  });
});

describe("refresh", () => {
  it("posts the refresh token and returns the new tokens", async () => {
    const fetchMock = mockFetch(jsonResponse(200, TOKENS));

    const result = await refresh("old-refresh");

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith("/api/auth/refresh")).toBe(true);
    expect(JSON.parse(options.body)).toEqual({ refresh_token: "old-refresh" });
    expect(result).toEqual(TOKENS);
  });

  it("throws on an invalid refresh token", async () => {
    mockFetch(jsonResponse(401, { detail: "Invalid refresh token" }));

    await expect(refresh("bad")).rejects.toMatchObject({ status: 401 });
  });
});

describe("logout", () => {
  it("posts the refresh token and returns null on 204", async () => {
    const fetchMock = mockFetch(new Response(null, { status: 204 }));

    const result = await logout("r1");

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith("/api/auth/logout")).toBe(true);
    expect(JSON.parse(options.body)).toEqual({ refresh_token: "r1" });
    expect(result).toBeNull();
  });
});