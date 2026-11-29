import { afterEach, describe, expect, it, vi } from "vitest";

import {
  AuthError,
  createClinician,
  getRetention,
  listClinicians,
  login,
  logout,
  purgeClinicians,
  refresh,
  revokeClinician,
  setRetention,
  updateClinician,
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

describe("createClinician", () => {
  const NEW_CLINICIAN = {
    email: "alan@example.com",
    fullName: "Alan Turing",
    password: "Generated-Pass-16",
  };

  it("posts the data with the bearer token and returns the new clinician", async () => {
    const fetchMock = mockFetch(jsonResponse(201, CLINICIANS[0]));

    const result = await createClinician("tok", NEW_CLINICIAN);

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith("/api/auth/clinicians")).toBe(true);
    expect(options.method).toBe("POST");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(options.headers["Content-Type"]).toBe("application/json");
    expect(JSON.parse(options.body)).toEqual({
      email: "alan@example.com",
      full_name: "Alan Turing",
      password: "Generated-Pass-16",
    });
    expect(result).toEqual(CLINICIANS[0]);
  });

  it("throws an AuthError with the status on a duplicate email", async () => {
    mockFetch(jsonResponse(409, { detail: "A user with this email already exists" }));

    const error = await createClinician("tok", NEW_CLINICIAN).catch((e) => e);

    expect(error).toBeInstanceOf(AuthError);
    expect(error.status).toBe(409);
    expect(error.message).toBe("A user with this email already exists");
  });

  it("keeps a generic message on a validation error", async () => {
    mockFetch(jsonResponse(422, { detail: [{ msg: "field required" }] }));

    const error = await createClinician("tok", NEW_CLINICIAN).catch((e) => e);

    expect(error.status).toBe(422);
    expect(error.message).toBe("Request failed");
  });
});

describe("updateClinician", () => {
  const USER_ID = "11111111-aaaa-bbbb-cccc-000000000001";

  it("patches only the given fields with the bearer token", async () => {
    const fetchMock = mockFetch(jsonResponse(200, CLINICIANS[0]));

    const result = await updateClinician("tok", USER_ID, { fullName: "Ada King" });

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith(`/api/auth/clinicians/${USER_ID}`)).toBe(true);
    expect(options.method).toBe("PATCH");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(options.headers["Content-Type"]).toBe("application/json");
    expect(JSON.parse(options.body)).toEqual({ full_name: "Ada King" });
    expect(result).toEqual(CLINICIANS[0]);
  });

  it("maps every field to the backend names", async () => {
    const fetchMock = mockFetch(jsonResponse(200, CLINICIANS[0]));

    await updateClinician("tok", USER_ID, {
      email: "new@example.com",
      fullName: "Ada King",
      password: "Generated-Pass-16",
    });

    const [, options] = fetchMock.mock.calls[0];
    expect(JSON.parse(options.body)).toEqual({
      email: "new@example.com",
      full_name: "Ada King",
      password: "Generated-Pass-16",
    });
  });

  it("throws an AuthError with the backend message on 409", async () => {
    mockFetch(jsonResponse(409, { detail: "A revoked account cannot be modified" }));

    const error = await updateClinician("tok", USER_ID, { email: "a@b.c" }).catch((e) => e);

    expect(error).toBeInstanceOf(AuthError);
    expect(error.status).toBe(409);
    expect(error.message).toBe("A revoked account cannot be modified");
  });

  it("reports 404 for an unknown clinician", async () => {
    mockFetch(jsonResponse(404, { detail: "Clinician not found" }));

    await expect(
      updateClinician("tok", USER_ID, { fullName: "X" }),
    ).rejects.toMatchObject({ status: 404 });
  });
});

describe("revokeClinician", () => {
  const USER_ID = "11111111-aaaa-bbbb-cccc-000000000001";

  it("posts to the revoke endpoint with the bearer token and no body", async () => {
    const fetchMock = mockFetch(new Response(null, { status: 204 }));

    const result = await revokeClinician("tok", USER_ID);

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith(`/api/auth/clinicians/${USER_ID}/revoke`)).toBe(true);
    expect(options.method).toBe("POST");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(options.headers["Content-Type"]).toBeUndefined();
    expect(options.body).toBeUndefined();
    expect(result).toBeNull();
  });

  it("reports 404 for an unknown clinician", async () => {
    mockFetch(jsonResponse(404, { detail: "Clinician not found" }));

    await expect(revokeClinician("tok", USER_ID)).rejects.toMatchObject({ status: 404 });
  });

  it("reports 403 when the caller is not an administrator", async () => {
    mockFetch(jsonResponse(403, { detail: "Administrator role required" }));

    const error = await revokeClinician("tok", USER_ID).catch((e) => e);

    expect(error).toBeInstanceOf(AuthError);
    expect(error.status).toBe(403);
  });
});

describe("purgeClinicians", () => {
  it("posts to the purge endpoint and returns the number of deleted accounts", async () => {
    const fetchMock = mockFetch(jsonResponse(200, { deleted: 2 }));

    const result = await purgeClinicians("tok");

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith("/api/auth/clinicians/purge")).toBe(true);
    expect(options.method).toBe("POST");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(options.body).toBeUndefined();
    expect(result).toEqual({ deleted: 2 });
  });

  it("throws an AuthError with the status on 401", async () => {
    mockFetch(jsonResponse(401, { detail: "Invalid or expired token" }));

    await expect(purgeClinicians("tok")).rejects.toMatchObject({ status: 401 });
  });
});

describe("getRetention", () => {
  it("gets the retention period with the bearer token", async () => {
    const fetchMock = mockFetch(jsonResponse(200, { revoked_retention_days: 30 }));

    const result = await getRetention("tok");

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith("/api/auth/settings/retention")).toBe(true);
    expect(options.method).toBe("GET");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(options.body).toBeUndefined();
    expect(result).toEqual({ revoked_retention_days: 30 });
  });

  it("returns null days when the period is disabled", async () => {
    mockFetch(jsonResponse(200, { revoked_retention_days: null }));

    await expect(getRetention("tok")).resolves.toEqual({ revoked_retention_days: null });
  });

  it("throws an AuthError with the status on 403", async () => {
    mockFetch(jsonResponse(403, { detail: "Administrator role required" }));

    await expect(getRetention("tok")).rejects.toMatchObject({ status: 403 });
  });
});

describe("setRetention", () => {
  it("puts the number of days with the bearer token", async () => {
    const fetchMock = mockFetch(jsonResponse(200, { revoked_retention_days: 15 }));

    const result = await setRetention("tok", 15);

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith("/api/auth/settings/retention")).toBe(true);
    expect(options.method).toBe("PUT");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(options.headers["Content-Type"]).toBe("application/json");
    expect(JSON.parse(options.body)).toEqual({ revoked_retention_days: 15 });
    expect(result).toEqual({ revoked_retention_days: 15 });
  });

  it("sends null to disable the automatic purge", async () => {
    const fetchMock = mockFetch(jsonResponse(200, { revoked_retention_days: null }));

    await setRetention("tok", null);

    const [, options] = fetchMock.mock.calls[0];
    expect(JSON.parse(options.body)).toEqual({ revoked_retention_days: null });
  });

  it("reports 422 for an invalid value", async () => {
    mockFetch(jsonResponse(422, { detail: [{ msg: "ensure this value is greater than 0" }] }));

    await expect(setRetention("tok", 0)).rejects.toMatchObject({ status: 422 });
  });
});