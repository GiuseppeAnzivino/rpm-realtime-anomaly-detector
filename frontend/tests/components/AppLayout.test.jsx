/**
 * TEST SUITE (APP LAYOUT)
 * Description: Unit and integration tests for `AppLayout` navigation, hash selection, section rendering, and logout flow.
 * Responsibility: Verifies title and section links, active section switching via hash or click, panel vs. section styling, and sign-out redirect behavior.
 * Independence: Uses Vitest, Testing Library, and mocked `AuthContext` without hitting backend services.
 */

//#region Import

// Testing
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, expect, test, vi } from "vitest";

// Component Under Test
import AppLayout from "../../src/components/AppLayout.jsx";

//#endregion

//#region Fixtures & Mocks

const { logout } = vi.hoisted(() => ({ logout: vi.fn() }));

vi.mock("../../src/context/AuthContext.jsx", () => ({
  useAuth: () => ({ logout }),
}));

const SECTIONS = [
  { id: "first", label: "First", content: <p>First content</p> },
  { id: "second", label: "Second", content: <p>Second content</p> },
  { id: "third", label: "Third" },
];

/**
 * Render `AppLayout` inside a `MemoryRouter` with a `/login` target route.
 *
 * @param {string} [entry="/admin"] - Initial router location including optional hash fragment.
 * @returns {ReturnType<typeof render>} Testing Library render result.
 */
function renderLayout(entry = "/admin") {
  return render(
    <MemoryRouter
      initialEntries={[entry]}
      future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
    >
      <Routes>
        <Route path="/admin" element={<AppLayout title="Test Area" sections={SECTIONS} />} />
        <Route path="/login" element={<p>Login page</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

//#endregion

//#region Lifecycle

afterEach(() => {
  cleanup();
  logout.mockReset();
});

//#endregion

//#region Tests

// Checks that the page title and all section navigation links render in order.
test("shows the title and one link per section", () => {
  renderLayout();

  expect(screen.getByText("Test Area")).toBeTruthy();
  const links = screen.getAllByRole("link");
  expect(links.map((link) => link.textContent)).toEqual(["First", "Second", "Third"]);
});

// Checks that only the first section is visible when the URL has no hash.
test("shows only the first section when there is no hash", () => {
  renderLayout();

  expect(screen.getByRole("heading", { level: 2, name: "First" })).toBeTruthy();
  expect(screen.getByText("First content")).toBeTruthy();
  expect(screen.queryByRole("heading", { level: 2, name: "Second" })).toBeNull();
  expect(screen.queryByText("Second content")).toBeNull();
});

// Checks that the section matching the URL hash is shown instead of the first.
test("shows only the section selected by the hash", () => {
  renderLayout("/admin#second");

  expect(screen.getByRole("heading", { level: 2, name: "Second" })).toBeTruthy();
  expect(screen.getByText("Second content")).toBeTruthy();
  expect(screen.queryByText("First content")).toBeNull();
});

// Checks fallback to the first section when the URL hash does not match any section.
test("falls back to the first section when the hash matches nothing", () => {
  renderLayout("/admin#unknown");

  expect(screen.getByRole("heading", { level: 2, name: "First" })).toBeTruthy();
});

// Checks that aria-current="page" is applied only to the active section link.
test("marks only the active link as the current page", () => {
  renderLayout("/admin#second");

  expect(screen.getByRole("link", { name: "Second" }).getAttribute("aria-current")).toBe("page");
  expect(screen.getByRole("link", { name: "First" }).getAttribute("aria-current")).toBeNull();
  expect(screen.getByRole("link", { name: "Third" }).getAttribute("aria-current")).toBeNull();
});

// Checks that clicking a section link switches the displayed section and active link.
test("clicking a link switches the visible section", () => {
  renderLayout();

  fireEvent.click(screen.getByRole("link", { name: "Second" }));

  expect(screen.getByRole("heading", { level: 2, name: "Second" })).toBeTruthy();
  expect(screen.queryByText("First content")).toBeNull();
  expect(screen.getByRole("link", { name: "Second" }).getAttribute("aria-current")).toBe("page");
});

// Checks that a section with content uses the "section" class rather than "panel".
test("a section with content is not wrapped in a panel", () => {
  renderLayout("/admin#first");

  const section = screen.getByRole("region", { name: "First" });
  expect(section.className).toBe("section");
});

// Checks that a section without content renders with the "panel" class.
test("a section without content is shown as a panel", () => {
  renderLayout("/admin#third");

  const section = screen.getByRole("region", { name: "Third" });
  expect(section.className).toBe("panel");
});

// Checks that clicking Sign out invokes logout once and navigates to /login.
test("sign out calls logout and goes to the login page", async () => {
  logout.mockResolvedValue(undefined);
  renderLayout();

  fireEvent.click(screen.getByRole("button", { name: "Sign out" }));

  await waitFor(() => expect(screen.getByText("Login page")).toBeTruthy());
  expect(logout).toHaveBeenCalledTimes(1);
});

//#endregion