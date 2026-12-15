/**
 * TEST SUITE (AUTH SERVICE)
 * Description: Unit tests for `authService` HTTP requests, bearer authentication, payload mapping, and `AuthError` handling.
 * Responsibility: Verifies login, refresh, logout, and clinician CRUD/revoke endpoints, request headers/bodies, HTTP status and network error mapping, and 204 null responses.
 * Independence: Uses Vitest and stubbed global `fetch` with synthetic JSON/HTTP `Response` objects without live network or backend calls.
 */

//#region Import

// Testing
import { afterEach, describe, expect, it, vi } from "vitest";

// Service & Error Under Test
import {
  AuthError,
  createClinician,
  deleteClinician,
  listClinicians,
  login,
  logout,
  refresh,
  revokeClinician,
  updateClinician,
} from "../../src/services/authService";

//#endregion

//#region Fixtures & Helpers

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

/**
 * Stub global `fetch` with a mock function resolving to `response`.
 *
 * @param {Response} response - Fetch response object returned by the mock.
 * @returns {ReturnType<typeof vi.fn>} Configured Vitest mock function bound to `globalThis.fetch`.
 */
function mockFetch(response) {
  const fn = vi.fn().mockResolvedValue(response);
  vi.stubGlobal("fetch", fn);
  return fn;
}

/**
 * Build a JSON `Response` instance with the given HTTP status and payload.
 *
 * @param {number} status - HTTP status code.
 * @param {unknown} data - Serializable response body.
 * @returns {Response} JSON-encoded fetch `Response`.
 */
function jsonResponse(status, data) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

//#endregion

//#region Lifecycle

afterEach(() => {
  vi.unstubAllGlobals();
});

//#endregion

//#region Tests

// Groups unit tests for user authentication via /api/auth/login.
describe("login", () => {
  // Checks that login sends POST /api/auth/login with email and password and returns tokens.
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

  // Checks that login sets Content-Type application/json and omits Authorization.
  it("sends JSON and no Authorization header", async () => {
    const fetchMock = mockFetch(jsonResponse(200, TOKENS));

    await login("admin@example.com", "secret");

    const [, options] = fetchMock.mock.calls[0];
    expect(options.headers["Content-Type"]).toBe("application/json");
    expect(options.headers.Authorization).toBeUndefined();
  });

  // Checks that a 401 response throws an AuthError with status 401 and backend detail message.
  it("throws an AuthError with the backend message on 401", async () => {
    mockFetch(jsonResponse(401, { detail: "Invalid email or password" }));

    const error = await login("a@b.c", "wrong").catch((e) => e);

    expect(error).toBeInstanceOf(AuthError);
    expect(error.status).toBe(401);
    expect(error.message).toBe("Invalid email or password");
  });

  // Checks that non-JSON error responses preserve status and fall back to "Request failed".
  it("uses a generic message when the error body is not JSON", async () => {
    mockFetch(new Response("Bad gateway", { status: 502 }));

    const error = await login("a@b.c", "x").catch((e) => e);

    expect(error.status).toBe(502);
    expect(error.message).toBe("Request failed");
  });

  // Checks that a network rejection produces an AuthError with status 0.
  it("reports status 0 when the gateway is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("failed")));

    const error = await login("a@b.c", "x").catch((e) => e);

    expect(error).toBeInstanceOf(AuthError);
    expect(error.status).toBe(0);
  });
});

// Groups unit tests for token renewal via /api/auth/refresh.
describe("refresh", () => {
  // Checks that refresh posts refresh_token to /api/auth/refresh and returns refreshed tokens.
  it("posts the refresh token and returns the new tokens", async () => {
    const fetchMock = mockFetch(jsonResponse(200, TOKENS));

    const result = await refresh("old-refresh");

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith("/api/auth/refresh")).toBe(true);
    expect(JSON.parse(options.body)).toEqual({ refresh_token: "old-refresh" });
    expect(result).toEqual(TOKENS);
  });

  // Checks that a 401 refresh error rejects with status 401.
  it("throws on an invalid refresh token", async () => {
    mockFetch(jsonResponse(401, { detail: "Invalid refresh token" }));

    await expect(refresh("bad")).rejects.toMatchObject({ status: 401 });
  });
});

// Groups unit tests for session termination via /api/auth/logout.
describe("logout", () => {
  // Checks that logout posts refresh_token to /api/auth/logout and resolves to null on HTTP 204.
  it("posts the refresh token and returns null on 204", async () => {
    const fetchMock = mockFetch(new Response(null, { status: 204 }));

    const result = await logout("r1");

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith("/api/auth/logout")).toBe(true);
    expect(JSON.parse(options.body)).toEqual({ refresh_token: "r1" });
    expect(result).toBeNull();
  });
});

// Groups unit tests for listing clinician accounts via GET /api/auth/clinicians.
describe("listClinicians", () => {
  // Checks that listClinicians sends GET with Bearer token and no Content-Type or body, returning clinicians.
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

  // Checks that HTTP 403 throws an AuthError with status 403 and the backend permission message.
  it("throws an AuthError with the status on 403", async () => {
    mockFetch(jsonResponse(403, { detail: "Administrator role required" }));

    const error = await listClinicians("tok").catch((e) => e);

    expect(error).toBeInstanceOf(AuthError);
    expect(error.status).toBe(403);
    expect(error.message).toBe("Administrator role required");
  });

  // Checks that a fetch failure rejects with status 0.
  it("reports status 0 when the gateway is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("failed")));

    await expect(listClinicians("tok")).rejects.toMatchObject({ status: 0 });
  });
});

// Groups unit tests for creating clinician accounts via POST /api/auth/clinicians.
describe("createClinician", () => {
  const NEW_CLINICIAN = {
    email: "alan@example.com",
    fullName: "Alan Turing",
    password: "Generated-Pass-16",
  };

  // Checks that createClinician posts snake_case fields with Bearer auth and returns the created record.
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

  // Checks that a 409 conflict throws an AuthError with the duplicate email message.
  it("throws an AuthError with the status on a duplicate email", async () => {
    mockFetch(jsonResponse(409, { detail: "A user with this email already exists" }));

    const error = await createClinician("tok", NEW_CLINICIAN).catch((e) => e);

    expect(error).toBeInstanceOf(AuthError);
    expect(error.status).toBe(409);
    expect(error.message).toBe("A user with this email already exists");
  });

  // Checks that a 422 validation error with non-string detail keeps a generic error message.
  it("keeps a generic message on a validation error", async () => {
    mockFetch(jsonResponse(422, { detail: [{ msg: "field required" }] }));

    const error = await createClinician("tok", NEW_CLINICIAN).catch((e) => e);

    expect(error.status).toBe(422);
    expect(error.message).toBe("Request failed");
  });
});

// Groups unit tests for updating clinician accounts via PATCH /api/auth/clinicians/:id.
describe("updateClinician", () => {
  const USER_ID = "11111111-aaaa-bbbb-cccc-000000000001";

  // Checks that updateClinician sends only provided fields in snake_case via PATCH with Bearer auth.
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

  // Checks that email, fullName, and password map to their backend payload keys.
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

  // Checks that a 409 response throws an AuthError carrying the backend conflict reason.
  it("throws an AuthError with the backend message on 409", async () => {
    mockFetch(jsonResponse(409, { detail: "A revoked account cannot be modified" }));

    const error = await updateClinician("tok", USER_ID, { email: "a@b.c" }).catch((e) => e);

    expect(error).toBeInstanceOf(AuthError);
    expect(error.status).toBe(409);
    expect(error.message).toBe("A revoked account cannot be modified");
  });

  // Checks that a 404 response rejects with status 404 for an unknown clinician ID.
  it("reports 404 for an unknown clinician", async () => {
    mockFetch(jsonResponse(404, { detail: "Clinician not found" }));

    await expect(
      updateClinician("tok", USER_ID, { fullName: "X" }),
    ).rejects.toMatchObject({ status: 404 });
  });
});

// Groups unit tests for revoking clinician accounts via POST /api/auth/clinicians/:id/revoke.
describe("revokeClinician", () => {
  const USER_ID = "11111111-aaaa-bbbb-cccc-000000000001";

  // Checks that revokeClinician posts to /revoke with Bearer token and no body, returning null on 204.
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

  // Checks that a 404 response rejects with status 404 for a non-existent clinician.
  it("reports 404 for an unknown clinician", async () => {
    mockFetch(jsonResponse(404, { detail: "Clinician not found" }));

    await expect(revokeClinician("tok", USER_ID)).rejects.toMatchObject({ status: 404 });
  });

  // Checks that a 403 response throws an AuthError with status 403 when lacking admin privileges.
  it("reports 403 when the caller is not an administrator", async () => {
    mockFetch(jsonResponse(403, { detail: "Administrator role required" }));

    const error = await revokeClinician("tok", USER_ID).catch((e) => e);

    expect(error).toBeInstanceOf(AuthError);
    expect(error.status).toBe(403);
  });
});

// Groups unit tests for deleting clinician accounts via DELETE /api/auth/clinicians/:id.
describe("deleteClinician", () => {
  const USER_ID = "11111111-aaaa-bbbb-cccc-000000000001";

  // Checks that deleteClinician sends DELETE with Bearer token and no body, returning null on 204.
  it("sends a DELETE with the bearer token and no body, and returns null on 204", async () => {
    const fetchMock = mockFetch(new Response(null, { status: 204 }));

    const result = await deleteClinician("tok", USER_ID);

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith(`/api/auth/clinicians/${USER_ID}`)).toBe(true);
    expect(options.method).toBe("DELETE");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(options.headers["Content-Type"]).toBeUndefined();
    expect(options.body).toBeUndefined();
    expect(result).toBeNull();
  });

  // Checks that deleteClinician targets the base clinician resource rather than /revoke.
  it("does not call the revoke endpoint", async () => {
    const fetchMock = mockFetch(new Response(null, { status: 204 }));

    await deleteClinician("tok", USER_ID);

    const [url] = fetchMock.mock.calls[0];
    expect(url.endsWith("/revoke")).toBe(false);
  });

  // Checks that a 404 response rejects with status 404 when the clinician is missing.
  it("reports 404 for an unknown clinician", async () => {
    mockFetch(jsonResponse(404, { detail: "Clinician not found" }));

    await expect(deleteClinician("tok", USER_ID)).rejects.toMatchObject({ status: 404 });
  });

  // Adjust the message to the one chosen in the backend for a non-revoked account.
  // Checks that a 409 response throws an AuthError with status 409 and the non-revoked account message.
  it("throws an AuthError with the backend message on 409 for an account that is not revoked", async () => {
    mockFetch(jsonResponse(409, { detail: "Only a revoked account can be deleted" }));

    const error = await deleteClinician("tok", USER_ID).catch((e) => e);

    expect(error).toBeInstanceOf(AuthError);
    expect(error.status).toBe(409);
    expect(error.message).toBe("Only a revoked account can be deleted");
  });

  // Checks that a 403 response throws an AuthError with status 403 for non-admin callers.
  it("reports 403 when the caller is not an administrator", async () => {
    mockFetch(jsonResponse(403, { detail: "Administrator role required" }));

    const error = await deleteClinician("tok", USER_ID).catch((e) => e);

    expect(error).toBeInstanceOf(AuthError);
    expect(error.status).toBe(403);
  });

  // Checks that a network error while calling DELETE rejects with status 0.
  it("reports status 0 when the gateway is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("failed")));

    await expect(deleteClinician("tok", USER_ID)).rejects.toMatchObject({ status: 0 });
  });
});

//#endregion