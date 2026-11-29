import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, expect, test, vi } from "vitest";

import AppLayout from "../../src/components/AppLayout.jsx";

const { logout } = vi.hoisted(() => ({ logout: vi.fn() }));

vi.mock("../../src/context/AuthContext.jsx", () => ({
  useAuth: () => ({ logout }),
}));

const SECTIONS = [
  { id: "first", label: "First", content: <p>First content</p> },
  { id: "second", label: "Second", content: <p>Second content</p> },
  { id: "third", label: "Third" },
];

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

afterEach(() => {
  cleanup();
  logout.mockReset();
});

test("shows the title and one link per section", () => {
  renderLayout();

  expect(screen.getByText("Test Area")).toBeTruthy();
  const links = screen.getAllByRole("link");
  expect(links.map((link) => link.textContent)).toEqual(["First", "Second", "Third"]);
});

test("shows only the first section when there is no hash", () => {
  renderLayout();

  expect(screen.getByRole("heading", { level: 2, name: "First" })).toBeTruthy();
  expect(screen.getByText("First content")).toBeTruthy();
  expect(screen.queryByRole("heading", { level: 2, name: "Second" })).toBeNull();
  expect(screen.queryByText("Second content")).toBeNull();
});

test("shows only the section selected by the hash", () => {
  renderLayout("/admin#second");

  expect(screen.getByRole("heading", { level: 2, name: "Second" })).toBeTruthy();
  expect(screen.getByText("Second content")).toBeTruthy();
  expect(screen.queryByText("First content")).toBeNull();
});

test("falls back to the first section when the hash matches nothing", () => {
  renderLayout("/admin#unknown");

  expect(screen.getByRole("heading", { level: 2, name: "First" })).toBeTruthy();
});

test("marks only the active link as the current page", () => {
  renderLayout("/admin#second");

  expect(screen.getByRole("link", { name: "Second" }).getAttribute("aria-current")).toBe("page");
  expect(screen.getByRole("link", { name: "First" }).getAttribute("aria-current")).toBeNull();
  expect(screen.getByRole("link", { name: "Third" }).getAttribute("aria-current")).toBeNull();
});

test("clicking a link switches the visible section", () => {
  renderLayout();

  fireEvent.click(screen.getByRole("link", { name: "Second" }));

  expect(screen.getByRole("heading", { level: 2, name: "Second" })).toBeTruthy();
  expect(screen.queryByText("First content")).toBeNull();
  expect(screen.getByRole("link", { name: "Second" }).getAttribute("aria-current")).toBe("page");
});

test("a section with content is not wrapped in a panel", () => {
  renderLayout("/admin#first");

  const section = screen.getByRole("region", { name: "First" });
  expect(section.className).toBe("section");
});

test("a section without content is shown as a panel", () => {
  renderLayout("/admin#third");

  const section = screen.getByRole("region", { name: "Third" });
  expect(section.className).toBe("panel");
});

test("sign out calls logout and goes to the login page", async () => {
  logout.mockResolvedValue(undefined);
  renderLayout();

  fireEvent.click(screen.getByRole("button", { name: "Sign out" }));

  await waitFor(() => expect(screen.getByText("Login page")).toBeTruthy());
  expect(logout).toHaveBeenCalledTimes(1);
});