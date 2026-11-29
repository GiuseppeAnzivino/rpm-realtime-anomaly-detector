import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import * as authService from "../services/authService";
import { getRole } from "../utils/jwt";

const REFRESH_KEY = "rpm.refreshToken";

const AuthContext = createContext(null);

// sessionStorage can throw (private mode, disabled storage): never crash the app
function readStoredToken() {
  try {
    return sessionStorage.getItem(REFRESH_KEY);
  } catch {
    return null;
  }
}

function writeStoredToken(token) {
  try {
    if (token) sessionStorage.setItem(REFRESH_KEY, token);
    else sessionStorage.removeItem(REFRESH_KEY);
  } catch {
    // storage unavailable: the session just won't survive a reload
  }
}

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

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside an AuthProvider");
  return context;
}