/**
 * COMPONENT (PROTECTED ROUTES)
 * Description: Route guard that restricts access to authenticated users and allowed roles.
 * Responsibility: Displays a loading state while restoring session, redirects unauthenticated or unauthorized users, and renders nested routes when allowed.
 * Independence: Relies on React Router and AuthContext for authentication status and user role.
 */

//#region Import

// Third party
import { Navigate, Outlet } from "react-router-dom";

// Application context
import { useAuth } from "../context/AuthContext.jsx";

//#endregion

//#region Constants

// Default home path for each known role when redirecting unauthorized access.
const HOME_BY_ROLE = {
  admin: "/admin",
  clinician: "/clinician",
};

//#endregion

//#region Components

/**
 * Guard a group of nested routes based on authentication status and optional role.
 *
 * @param {object} props - Component props.
 * @param {string} [props.role] - Required user role to access the route group, if restricted.
 * @returns {import("react").JSX.Element} Loading status, redirect element, or nested route outlet.
 */
export default function ProtectedRoute({ role }) {
  const { status, role: currentRole } = useAuth();

  // Wait for session restoration after reload before redirecting so valid sessions are not bounced.
  if (status === "loading") {
    return <p role="status">Loading...</p>;
  }
  if (status !== "authenticated") {
    return <Navigate to="/login" replace />;
  }
  // Redirect to the user's own home route when their role is not permitted here.
  if (role && currentRole !== role) {
    return <Navigate to={HOME_BY_ROLE[currentRole] ?? "/login"} replace />;
  }
  return <Outlet />;
}

//#endregion