/**
 * TEST SUITE (ADMIN PAGE)
 * Description: Integration tests for `AdminPage` title, navigation sections, default view, and hash-based section switching.
 * Responsibility: Verifies administrator area heading, navigation links for management and analytics sections, default Clinician Management content, and isolated rendering for `#ingestion` and `#analytics` hashes.
 * Independence: Uses Vitest, Testing Library, React Router `MemoryRouter`, and mocked `AuthContext`.
 */

//#region Import

// Testing
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, test, vi } from "vitest";

// Page Under Test
import AdminPage from "../../src/pages/AdminPage.jsx";

//#endregion

//#region Fixtures & Mocks

vi.mock("../../src/context/AuthContext.jsx", () => ({
  useAuth: () => ({ logout: vi.fn() }),
}));

/**
 * Render `AdminPage` inside a `MemoryRouter` at the given initial route.
 *
 * @param {string} [entry="/admin"] - Initial router location including optional hash fragment.
 * @returns {ReturnType<typeof render>} Testing Library render result.
 */
function renderPage(entry = "/admin") {
  return render(
    <MemoryRouter
      initialEntries={[entry]}
      future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
    >
      <AdminPage />
    </MemoryRouter>,
  );
}

//#endregion

//#region Lifecycle

afterEach(cleanup);

//#endregion

//#region Tests

// Checks that the Administrator Area title renders on the page.
test("shows the administrator area title", () => {
  renderPage();

  expect(screen.getByText("Administrator Area")).toBeTruthy();
});

// Checks that navigation links for Clinician Management, Ingestion Management, and Analytic Overview appear in order.
test("offers the three administration sections", () => {
  renderPage();

  const links = screen.getAllByRole("link");
  expect(links.map((link) => link.textContent)).toEqual([
    "Clinician Management",
    "Ingestion Management",
    "Analytic Overview",
  ]);
});

// Checks that the page defaults to Clinician Management with Create clinician visible and Ingestion hidden.
test("opens on Clinician Management with its operations", () => {
  renderPage();

  expect(screen.getByRole("heading", { level: 2, name: "Clinician Management" })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Create clinician" })).toBeTruthy();
  expect(screen.queryByRole("heading", { level: 2, name: "Ingestion Management" })).toBeNull();
});

// Checks that navigating with #ingestion or #analytics displays only the matching section heading.
test.each([
  ["#ingestion", "Ingestion Management"],
  ["#analytics", "Analytic Overview"],
])("the hash %s shows only that section", (hash, label) => {
  renderPage(`/admin${hash}`);

  expect(screen.getByRole("heading", { level: 2, name: label })).toBeTruthy();
  expect(screen.queryByRole("heading", { name: "Create clinician" })).toBeNull();
});

//#endregion