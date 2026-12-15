/**
 * TEST SUITE (NOT FOUND PAGE)
 * Description: Integration test for `NotFoundPage` fallback heading and home navigation link.
 * Responsibility: Verifies that the "Page not found" heading renders alongside a "Back to home" link pointing to `/`.
 * Independence: Uses Vitest, Testing Library, and React Router `MemoryRouter` without external dependencies.
 */

//#region Import

// Testing
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { expect, test } from "vitest";

// Page Under Test
import NotFoundPage from "../../src/pages/NotFoundPage.jsx";

//#endregion

//#region Tests

// Checks that NotFoundPage renders the "Page not found" heading and a "Back to home" link to "/".
test("shows the not found message and a link home", () => {
  render(
    <MemoryRouter
      future={{
        v7_startTransition: true,
        v7_relativeSplatPath: true,
      }}
    >
      <NotFoundPage />
    </MemoryRouter>
  );

  expect(screen.getByRole("heading", { name: "Page not found" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Back to home" })).toHaveAttribute("href", "/");
});

//#endregion