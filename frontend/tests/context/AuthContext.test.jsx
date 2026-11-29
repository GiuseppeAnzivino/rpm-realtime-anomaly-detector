import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider, useAuth } from "../../src/context/AuthContext";
import * as authService from "../../src/services/authService";

vi.mock("../../src/services/authService");

function makeToken(payload) {
  const part = (o) => btoa(JSON.stringify(o)).replace(/=+$/, "");
  return `${part({ alg: "HS256" })}.${part(payload)}.sig`;
}

const ADMIN_TOKENS = {
  access_token: makeToken({ sub: "1", role: "admin" }),
  refresh_token: "refresh-1",
  expires_in: 900,
};

function renderAuth() {
  return renderHook(() => useAuth(), { wrapper: AuthProvider });
}

beforeEach(() => {
  vi.resetAllMocks();
  sessionStorage.clear();
});

describe("AuthProvider", () => {
  it("starts unauthenticated when nothing is stored", () => {
    const { result } = renderAuth();

    expect(result.current.status).toBe("unauthenticated");
    expect(result.current.isAuthenticated).toBe(false);
    expect(result.current.role).toBeNull();
  });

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

  it("drops an invalid stored refresh token", async () => {
    sessionStorage.setItem("rpm.refreshToken", "expired");
    authService.refresh.mockRejectedValue(new Error("Invalid refresh token"));

    const { result } = renderAuth();

    await waitFor(() => expect(result.current.status).toBe("unauthenticated"));
    expect(sessionStorage.getItem("rpm.refreshToken")).toBeNull();
  });
});

describe("useAuth", () => {
  it("throws when used outside an AuthProvider", () => {
    vi.spyOn(console, "error").mockImplementation(() => {});

    expect(() => renderHook(() => useAuth())).toThrow(
      "useAuth must be used inside an AuthProvider",
    );
  });
});