import { afterEach, describe, expect, it, vi } from "vitest";

import {
  AuthError,
  listClinicians,
  login,
  logout,
  refresh,
} from "../../src/services/authService";

const TOKENS = { access_token: "a1", refresh_token: "r1", expires_in: 900 };

const CLINICIANS = [
  {
    user_id: "11111111-aaaa-bbbb-cccc-000000000001",
    email: "ada@example.com",
    full_name: "Ada Lovelace",
    role: "clinician",
    is_active: true,
    revoked_at: null,
  },
];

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

  it("sends JSON and no Authorization header", async () => {
    const fetchMock = mockFetch(jsonResponse(200, TOKENS));

    await login("admin@example.com", "secret");

    const [, options] = fetchMock.mock.calls[0];
    expect(options.headers["Content-Type"]).toBe("application/json");
    expect(options.headers.Authorization).toBeUndefined();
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

describe("listClinicians", () => {
  it("gets the list with the bearer token and no body", async () => {
    const fetchMock = mockFetch(jsonResponse(200, CLINICIANS));

    const result = await listClinicians("tok");

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith("/api/auth/clinicians")).toBe(true);
    expect(options.method).toBe("GET");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(options.headers["Content-Type"]).toBeUndefined();
    expect(options.body).toBeUndefined();
    expect(result).toEqual(CLINICIANS);
  });

  it("throws an AuthError with the status on 403", async () => {
    mockFetch(jsonResponse(403, { detail: "Administrator role required" }));

    const error = await listClinicians("tok").catch((e) => e);

    expect(error).toBeInstanceOf(AuthError);
    expect(error.status).toBe(403);
    expect(error.message).toBe("Administrator role required");
  });

  it("reports status 0 when the gateway is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("failed")));

    await expect(listClinicians("tok")).rejects.toMatchObject({ status: 0 });
  });
});