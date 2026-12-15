/**
 * TEST SUITE (CLINICIAN PAGE)
 * Description: Integration test for `ClinicianPage` title and section navigation links.
 * Responsibility: Verifies that the Clinician Area heading and anchor links for Real-time anomalies and History render with expected `#anomalies` and `#history` targets.
 * Independence: Uses Vitest, Testing Library, React Router `MemoryRouter`, and mocked `AuthContext`.
 */

//#region Import

// Testing
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";

// Page & Context Under Test
import ClinicianPage from "../../src/pages/ClinicianPage.jsx";
import { useAuth } from "../../src/context/AuthContext.jsx";

//#endregion

//#region Fixtures & Mocks

vi.mock("../../src/context/AuthContext.jsx");

//#endregion

//#region Lifecycle

beforeEach(() => {
  useAuth.mockReturnValue({ logout: vi.fn() });
});

//#endregion

//#region Tests

// Checks that Clinician Area renders with Real-time anomalies and History links pointing to #anomalies and #history.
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

//#endregion