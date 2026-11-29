import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, test, vi } from "vitest";

import AdminPage from "../../src/pages/AdminPage.jsx";

vi.mock("../../src/context/AuthContext.jsx", () => ({
  useAuth: () => ({ logout: vi.fn() }),
}));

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

afterEach(cleanup);

test("shows the administrator area title", () => {
  renderPage();

  expect(screen.getByText("Administrator Area")).toBeTruthy();
});

test("offers the three administration sections", () => {
  renderPage();

  const links = screen.getAllByRole("link");
  expect(links.map((link) => link.textContent)).toEqual([
    "Clinician Management",
    "Ingestion Management",
    "Analytic Overview",
  ]);
});

test("opens on Clinician Management with its operations", () => {
  renderPage();

  expect(screen.getByRole("heading", { level: 2, name: "Clinician Management" })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Create clinician" })).toBeTruthy();
  expect(screen.queryByRole("heading", { level: 2, name: "Ingestion Management" })).toBeNull();
});

test.each([
  ["#ingestion", "Ingestion Management"],
  ["#analytics", "Analytic Overview"],
])("the hash %s shows only that section", (hash, label) => {
  renderPage(`/admin${hash}`);

  expect(screen.getByRole("heading", { level: 2, name: label })).toBeTruthy();
  expect(screen.queryByRole("heading", { name: "Create clinician" })).toBeNull();
});