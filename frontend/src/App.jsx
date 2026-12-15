/**
 * ROOT COMPONENT (APP)
 * Description: Defines application route hierarchy, role-protected sections, and fallback views.
 * Responsibility: Maps URL paths to login, admin, clinician, and not-found pages while guarding role-restricted routes via ProtectedRoute.
 * Independence: Depends on react-router-dom routing primitives, page views, and the ProtectedRoute layout/guard component.
 */

//#region Import

// Routing
import { Navigate, Route, Routes } from "react-router-dom";

// Pages
import LoginPage from "./pages/LoginPage.jsx";
import AdminPage from "./pages/AdminPage.jsx";
import ClinicianPage from "./pages/ClinicianPage.jsx";
import NotFoundPage from "./pages/NotFoundPage.jsx";

// Components
import ProtectedRoute from "./components/ProtectedRoute.jsx";

//#endregion

//#region Component

/**
 * Render top-level application routes and role-based access guards.
 *
 * @returns {JSX.Element} Configured route tree for the frontend application.
 */
export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/login" replace />} />
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedRoute role="admin" />}>
        <Route path="/admin" element={<AdminPage />} />
      </Route>
      <Route element={<ProtectedRoute role="clinician" />}>
        <Route path="/clinician" element={<ClinicianPage />} />
      </Route>
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}

//#endregion