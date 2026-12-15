/**
 * CONTEXT (AUTH CONTEXT)
 * Description: Authentication context providing session state, login, logout, and reload restoration.
 * Responsibility: Manages access and refresh tokens, restores sessions on load, and exposes auth state and actions.
 * Independence: Delegates authentication requests to authService and role extraction to the jwt utility.
 */

//#region Import

// React
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

// Services
import * as authService from "../services/authService";

// Utilities
import { getRole } from "../utils/jwt";

//#endregion

//#region Constants

// Storage key used to persist the refresh token across page reloads.
const REFRESH_KEY = "rpm.refreshToken";

const AuthContext = createContext(null);

//#endregion

//#region Helpers

/**
 * Read the stored refresh token from sessionStorage without throwing.
 *
 * @returns {string | null} The stored refresh token, or null if unavailable.
 */
function readStoredToken() {
  // sessionStorage can throw (private mode, disabled storage): never crash the app
  try {
    return sessionStorage.getItem(REFRESH_KEY);
  } catch {
    return null;
  }
}

/**
 * Persist or remove the refresh token in sessionStorage without throwing.
 *
 * @param {string | null | undefined} token - Refresh token to store, or falsy to remove it.
 */
function writeStoredToken(token) {
  try {
    if (token) sessionStorage.setItem(REFRESH_KEY, token);
    else sessionStorage.removeItem(REFRESH_KEY);
  } catch {
    // storage unavailable: the session just won't survive a reload
  }
}

//#endregion

//#region Context

/**
 * Provide authentication state and login/logout actions to descendant components.
 *
 * @param {object} props - Component props.
 * @param {import("react").ReactNode} props.children - Child components rendered within the provider.
 * @returns {import("react").JSX.Element} The authentication context provider element.
 */
export function AuthProvider({ children }) {
  // The access token lives only in memory; the refresh token is also kept in
  // sessionStorage so a page reload can get a new access token.
  const [session, setSession] = useState(null);
  const [status, setStatus] = useState(() =>
    readStoredToken() ? "loading" : "unauthenticated",
  );
  const restoreStarted = useRef(false);

  const startSession = useCallback((tokens) => {
    writeStoredToken(tokens.refresh_token);
    setSession({
      accessToken: tokens.access_token,
      refreshToken: tokens.refresh_token,
      role: getRole(tokens.access_token),
    });
    setStatus("authenticated");
  }, []);

  const clearSession = useCallback(() => {
    writeStoredToken(null);
    setSession(null);
    setStatus("unauthenticated");
  }, []);

  // On page load, trade the stored refresh token for a fresh session.
  // The ref makes this run once even under React StrictMode: the backend
  // revokes a refresh token as soon as it is used, so a second call would fail.
  useEffect(() => {
    if (restoreStarted.current) return;
    restoreStarted.current = true;

    const stored = readStoredToken();
    if (!stored) return;
    authService.refresh(stored).then(startSession).catch(clearSession);
  }, [startSession, clearSession]);

  const login = useCallback(
    async (email, password) => {
      const tokens = await authService.login(email, password);
      startSession(tokens);
      return getRole(tokens.access_token);
    },
    [startSession],
  );

  const logout = useCallback(async () => {
    const refreshToken = session?.refreshToken;
    // Clear first so the UI reacts immediately, even if the server is down
    clearSession();
    if (!refreshToken) return;
    try {
      await authService.logout(refreshToken);
    } catch {
      // the token will expire on its own
    }
  }, [session, clearSession]);

  const value = useMemo(
    () => ({
      status,
      isAuthenticated: status === "authenticated",
      role: session?.role ?? null,
      accessToken: session?.accessToken ?? null,
      login,
      logout,
    }),
    [status, session, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/**
 * Access the authentication context value inside an AuthProvider subtree.
 *
 * @returns {object} The current authentication context value.
 * @throws {Error} When called outside an AuthProvider.
 */
export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside an AuthProvider");
  return context;
}

//#endregion