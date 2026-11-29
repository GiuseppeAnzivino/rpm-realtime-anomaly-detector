import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

const HOME_BY_ROLE = {
  admin: "/admin",
  clinician: "/clinician",
};

/**
 * Protegge un gruppo di route.
 * - Sessione in ripristino (dopo un ricaricamento): mostra un'attesa, senza reindirizzare.
 * - Non autenticato: rimanda a /login.
 * - Ruolo non consentito: rimanda all'area del proprio ruolo.
 */
export default function ProtectedRoute({ role }) {
  const { status, role: currentRole } = useAuth();

  if (status === "loading") {
    return <p role="status">Loading...</p>;
  }
  if (status !== "authenticated") {
    return <Navigate to="/login" replace />;
  }
  if (role && currentRole !== role) {
    return <Navigate to={HOME_BY_ROLE[currentRole] ?? "/login"} replace />;
  }
  return <Outlet />;
}