/**
 * SHARED TEST HELPERS (TESTS ROOT)
 * Description: Shared test utilities located at the root of `tests/` for mock lifecycle setup, rendering, scoped queries, and fixture data.
 * Responsibility: Provides shared Vitest/Testing Library helpers and sample fixtures (currently focused on clinician management scenarios, with room for broader cross-feature helpers).
 * Independence: Uses Vitest and Testing Library with mocked auth, service, and password generator modules.
 */

//#region Import

// Testing
import { render, screen, within } from "@testing-library/react";
import { beforeEach, vi } from "vitest";

// Component & Dependencies Under Test
import ClinicianAccounts from "../src/components/clinicians/ClinicianAccounts.jsx";
import { useAuth } from "../src/context/AuthContext.jsx";
import { listClinicians } from "../src/services/authService.js";
import { generatePassword } from "../src/utils/password.js";

//#endregion

//#region Fixtures

// Sample active clinician fixture (currently used in clinician test suites).
export const ADA = {
  user_id: "11111111-aaaa-bbbb-cccc-000000000001",
  email: "ada@example.com",
  full_name: "Ada Lovelace",
  role: "clinician",
  is_active: true,
  revoked_at: null,
};

// Sample revoked clinician fixture (currently used in clinician test suites).
export const GRACE = {
  user_id: "22222222-aaaa-bbbb-cccc-000000000002",
  email: "grace@example.com",
  full_name: "Grace Hopper",
  role: "clinician",
  is_active: false,
  revoked_at: "2026-11-01T10:00:00Z",
};

//#endregion

//#region Lifecycle & Render Helpers

/**
 * Register a `beforeEach` hook that resets mocks and sets default auth and password generator stubs.
 *
 * @returns {void}
 */
export function setupClinicianTests() {
  beforeEach(() => {
    vi.resetAllMocks();
    useAuth.mockReturnValue({ accessToken: "tok" });
    generatePassword.mockReturnValue("Generated-Pass-16");
  });
}

/**
 * Mock `listClinicians` resolution and render `ClinicianAccounts`.
 *
 * @param {Array<Record<string, unknown>>} [clinicians=[]] - Clinician records returned by `listClinicians`.
 * @returns {ReturnType<typeof render>} Testing Library render result.
 */
export function renderClinicianAccounts(clinicians = []) {
  listClinicians.mockResolvedValue(clinicians);
  return render(<ClinicianAccounts />);
}

//#endregion

//#region Region Queries & Actions

/**
 * Scope Testing Library queries to the Create clinician region.
 *
 * @returns {ReturnType<typeof within>} Scoped query helpers for the create card.
 */
export function createCard() {
  return within(screen.getByRole("region", { name: "Create clinician" }));
}

/**
 * Scope Testing Library queries to the Edit clinician region.
 *
 * @returns {ReturnType<typeof within>} Scoped query helpers for the edit card.
 */
export function editCard() {
  return within(screen.getByRole("region", { name: "Edit clinician" }));
}

/**
 * Scope Testing Library queries to the Revoke clinician region.
 *
 * @returns {ReturnType<typeof within>} Scoped query helpers for the revoke card.
 */
export function revokeCard() {
  return within(screen.getByRole("region", { name: "Revoke clinician" }));
}

/**
 * Scope Testing Library queries to the Delete clinician region.
 *
 * @returns {ReturnType<typeof within>} Scoped query helpers for the delete card.
 */
export function deleteCard() {
  return within(screen.getByRole("region", { name: "Delete clinician" }));
}

/**
 * Populate the Create clinician form with sample details and optionally click Generate password.
 *
 * @param {ReturnType<typeof import("@testing-library/user-event").default.setup>} user - Configured `userEvent` instance.
 * @param {{ generate?: boolean }} [options] - Whether to click the Generate password button.
 * @returns {Promise<ReturnType<typeof within>>} Scoped query helpers for the create card.
 */
export async function fillCreateForm(user, { generate = true } = {}) {
  const card = createCard();
  await user.type(card.getByLabelText("Full name"), "Alan Turing");
  await user.type(card.getByLabelText("Email"), "alan@example.com");
  if (generate) {
    await user.click(card.getByRole("button", { name: "Generate password" }));
  }
  return card;
}

/**
 * Render `ClinicianAccounts` with `ADA`, select her row, and return the Edit clinician card queries.
 *
 * @param {ReturnType<typeof import("@testing-library/user-event").default.setup>} user - Configured `userEvent` instance.
 * @returns {Promise<ReturnType<typeof within>>} Scoped query helpers for the edit card.
 */
export async function renderAndSelectAda(user) {
  renderClinicianAccounts([ADA]);
  await user.click(await screen.findByText("Ada Lovelace"));
  return editCard();
}

//#endregion