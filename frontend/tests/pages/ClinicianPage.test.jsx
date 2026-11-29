import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, test, expect } from "vitest";
import ClinicianPage from "../../src/pages/ClinicianPage.jsx";

import { vi } from "vitest";
import { useAuth } from "../../src/context/AuthContext.jsx";

vi.mock("../../src/context/AuthContext.jsx");

beforeEach(() => {
  useAuth.mockReturnValue({ logout: vi.fn() });
});

test("renders the clinician area and its sections", () => {
  render(
    <MemoryRouter
      future={{
        v7_startTransition: true,
        v7_relativeSplatPath: true,
      }}
    >
      <ClinicianPage />
    </MemoryRouter>
  );

  expect(screen.getByText("Clinician Area")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Real-time anomalies" }).getAttribute("href")).toMatch(/#anomalies$/);
  expect(screen.getByRole("link", { name: "History" }).getAttribute("href")).toMatch(/#history$/);
});