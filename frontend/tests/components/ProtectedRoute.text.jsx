import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";
import ProtectedRoute from "../../src/components/ProtectedRoute.jsx";
import { useAuth } from "../../src/context/AuthContext.jsx";

vi.mock("../../src/context/AuthContext.jsx");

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

beforeEach(() => {
  vi.resetAllMocks();
});

test("redirects to login when not authenticated", () => {
  useAuth.mockReturnValue({ status: "unauthenticated", role: null });
  renderAt("/admin");

  expect(screen.getByText("login page")).toBeInTheDocument();
});

test("shows a waiting message while the session is restored", () => {
  useAuth.mockReturnValue({ status: "loading", role: null });
  renderAt("/admin");

  expect(screen.getByRole("status")).toHaveTextContent("Loading");
  expect(screen.queryByText("login page")).not.toBeInTheDocument();
});

test("lets an admin into the admin area", () => {
  useAuth.mockReturnValue({ status: "authenticated", role: "admin" });
  renderAt("/admin");

  expect(screen.getByText("admin page")).toBeInTheDocument();
});

test("sends a clinician back to the clinician area", () => {
  useAuth.mockReturnValue({ status: "authenticated", role: "clinician" });
  renderAt("/admin");

  expect(screen.getByText("clinician page")).toBeInTheDocument();
});