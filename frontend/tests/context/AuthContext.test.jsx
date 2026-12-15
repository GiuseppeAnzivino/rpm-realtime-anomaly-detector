/**
 * TEST SUITE (AUTH CONTEXT)
 * Description: Unit and integration tests for `AuthProvider` session lifecycle and `useAuth` hook guard.
 * Responsibility: Verifies initial unauthenticated state, login and logout flows, refresh-token session restoration and error fallback, and error thrown outside `AuthProvider`.
 * Independence: Uses Vitest, Testing Library `renderHook`, `sessionStorage`, and mocked `authService`.
 */

//#region Import

// Testing
import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

// Context & Service Under Test
import { AuthProvider, useAuth } from "../../src/context/AuthContext";
import * as authService from "../../src/services/authService";

//#endregion

//#region Fixtures & Mocks

vi.mock("../../src/services/authService");

/**
 * Build a minimal unsigned JWT string with a base64url-encoded payload.
 *
 * @param {Record<string, unknown>} payload - Claims object encoded into the JWT payload segment.
 * @returns {string} Synthetic JWT token string.
 */
function makeToken(payload) {
  const part = (o) => btoa(JSON.stringify(o)).replace(/=+$/, "");
  return `${part({ alg: "HS256" })}.${part(payload)}.sig`;
}

const ADMIN_TOKENS = {
  access_token: makeToken({ sub: "1", role: "admin" }),
  refresh_token: "refresh-1",
  expires_in: 900,
};

/**
 * Render `useAuth` wrapped inside `AuthProvider`.
 *
 * @returns {ReturnType<typeof renderHook>} Hook test result exposing `useAuth` state and actions.
 */
function renderAuth() {
  return renderHook(() => useAuth(), { wrapper: AuthProvider });
}

//#endregion

//#region Lifecycle

beforeEach(() => {
  vi.resetAllMocks();
  sessionStorage.clear();
});

//#endregion

//#region Tests

// Groups session initialization, login, logout, and refresh-token restoration tests for AuthProvider.
describe("AuthProvider", () => {
  // Checks that the auth state starts unauthenticated with no role when sessionStorage is empty.
  it("starts unauthenticated when nothing is stored", () => {
    const { result } = renderAuth();

    expect(result.current.status).toBe("unauthenticated");
    expect(result.current.isAuthenticated).toBe(false);
    expect(result.current.role).toBeNull();
  });

  // Checks that a successful login stores the refresh token and sets authenticated state and role.
  it("login stores the session and returns the role", async () => {
    authService.login.mockResolvedValue(ADMIN_TOKENS);
    const { result } = renderAuth();

    let role;
    await act(async () => {
      role = await result.current.login("admin@example.com", "secret");
    });

    expect(authService.login).toHaveBeenCalledWith("admin@example.com", "secret");
    expect(role).toBe("admin");
    expect(result.current.isAuthenticated).toBe(true);
    expect(result.current.role).toBe("admin");
    expect(result.current.accessToken).toBe(ADMIN_TOKENS.access_token);
    expect(sessionStorage.getItem("rpm.refreshToken")).toBe("refresh-1");
  });

  // Checks that a failed login rethrows the error and keeps the user unauthenticated without storing a token.
  it("login failure rethrows and stays unauthenticated", async () => {
    authService.login.mockRejectedValue(new Error("Invalid email or password"));
    const { result } = renderAuth();

    await act(async () => {
      await expect(result.current.login("a@b.c", "bad")).rejects.toThrow(
        "Invalid email or password",
      );
    });

    expect(result.current.status).toBe("unauthenticated");
    expect(sessionStorage.getItem("rpm.refreshToken")).toBeNull();
  });

  // Checks that logout calls authService.logout with the stored refresh token and resets session state.
  it("logout revokes the refresh token and clears the session", async () => {
    authService.login.mockResolvedValue(ADMIN_TOKENS);
    authService.logout.mockResolvedValue(null);
    const { result } = renderAuth();
    await act(async () => {
      await result.current.login("a@b.c", "x");
    });

    await act(async () => {
      await result.current.logout();
    });

    expect(authService.logout).toHaveBeenCalledWith("refresh-1");
    expect(result.current.status).toBe("unauthenticated");
    expect(result.current.accessToken).toBeNull();
    expect(sessionStorage.getItem("rpm.refreshToken")).toBeNull();
  });

  // Checks that local session state is still cleared when the backend logout request rejects.
  it("logout clears the session even if the server call fails", async () => {
    authService.login.mockResolvedValue(ADMIN_TOKENS);
    authService.logout.mockRejectedValue(new Error("down"));
    const { result } = renderAuth();
    await act(async () => {
      await result.current.login("a@b.c", "x");
    });

    await act(async () => {
      await result.current.logout();
    });

    expect(result.current.status).toBe("unauthenticated");
  });

  // Checks that a stored refresh token triggers loading, refreshes tokens, and authenticates the session.
  it("restores the session from a stored refresh token", async () => {
    sessionStorage.setItem("rpm.refreshToken", "stored-refresh");
    authService.refresh.mockResolvedValue(ADMIN_TOKENS);

    const { result } = renderAuth();
    expect(result.current.status).toBe("loading");

    await waitFor(() => expect(result.current.status).toBe("authenticated"));
    expect(authService.refresh).toHaveBeenCalledWith("stored-refresh");
    expect(result.current.role).toBe("admin");
    expect(sessionStorage.getItem("rpm.refreshToken")).toBe("refresh-1");
  });

  // Checks that a failing stored refresh token clears storage and leaves the session unauthenticated.
  it("drops an invalid stored refresh token", async () => {
    sessionStorage.setItem("rpm.refreshToken", "expired");
    authService.refresh.mockRejectedValue(new Error("Invalid refresh token"));

    const { result } = renderAuth();

    await waitFor(() => expect(result.current.status).toBe("unauthenticated"));
    expect(sessionStorage.getItem("rpm.refreshToken")).toBeNull();
  });
});

// Groups hook-level guard tests for useAuth.
describe("useAuth", () => {
  // Checks that calling useAuth outside AuthProvider throws the expected guard error.
  it("throws when used outside an AuthProvider", () => {
    vi.spyOn(console, "error").mockImplementation(() => {});

    expect(() => renderHook(() => useAuth())).toThrow(
      "useAuth must be used inside an AuthProvider",
    );
  });
});

//#endregion