/**
 * TEST SUITE (PROTECTED ROUTE)
 * Description: Unit and routing tests for `ProtectedRoute` authentication states and role-based redirects.
 * Responsibility: Verifies redirect to `/login` when unauthenticated, loading status display during session restore, access grant for matching roles, and redirect for mismatched roles.
 * Independence: Uses Vitest, Testing Library, React Router `MemoryRouter`, and mocked `AuthContext`.
 */

//#region Import

// Testing
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";

// Component & Context Under Test
import ProtectedRoute from "../../src/components/ProtectedRoute.jsx";
import { useAuth } from "../../src/context/AuthContext.jsx";

//#endregion

//#region Fixtures & Mocks

vi.mock("../../src/context/AuthContext.jsx");

/**
 * Render `ProtectedRoute` guarding `/admin` within a `MemoryRouter` at the requested path.
 *
 * @param {string} path - Initial route entry path.
 * @returns {ReturnType<typeof render>} Testing Library render result.
 */
function renderAt(path) {
  return render(
    <MemoryRouter
      initialEntries={[path]}
      future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
    >
      <Routes>
        <Route path="/login" element={<p>login page</p>} />
        <Route path="/clinician" element={<p>clinician page</p>} />
        <Route element={<ProtectedRoute role="admin" />}>
          <Route path="/admin" element={<p>admin page</p>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

//#endregion

//#region Lifecycle

beforeEach(() => {
  vi.resetAllMocks();
});

//#endregion

//#region Tests

// Checks that unauthenticated users accessing a protected route are redirected to /login.
test("redirects to login when not authenticated", () => {
  useAuth.mockReturnValue({ status: "unauthenticated", role: null });
  renderAt("/admin");

  expect(screen.getByText("login page")).toBeInTheDocument();
});

// Checks that a status indicator with "Loading" appears while session restoration is in progress.
test("shows a waiting message while the session is restored", () => {
  useAuth.mockReturnValue({ status: "loading", role: null });
  renderAt("/admin");

  expect(screen.getByRole("status")).toHaveTextContent("Loading");
  expect(screen.queryByText("login page")).not.toBeInTheDocument();
});

// Checks that an authenticated user with the required role can access the protected route.
test("lets an admin into the admin area", () => {
  useAuth.mockReturnValue({ status: "authenticated", role: "admin" });
  renderAt("/admin");

  expect(screen.getByText("admin page")).toBeInTheDocument();
});

// Checks that an authenticated user with a different role is redirected to their own area.
test("sends a clinician back to the clinician area", () => {
  useAuth.mockReturnValue({ status: "authenticated", role: "clinician" });
  renderAt("/admin");

  expect(screen.getByText("clinician page")).toBeInTheDocument();
});

//#endregion