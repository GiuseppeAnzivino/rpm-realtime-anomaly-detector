/**
 * TEST SUITE (CLINICIAN ACCOUNTS)
 * Description: Integration tests for `ClinicianAccounts` rendering, row selection, account revocation, and state transitions.
 * Responsibility: Verifies presence of the clinicians table and create/edit/revoke/delete cards, and confirms that revoking a clinician disables editing and enables deletion.
 * Independence: Uses Vitest, Testing Library, `user-event`, shared clinician test helpers, and mocked auth/password modules.
 */

//#region Import

// Testing
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

// Component & Services Under Test
import ClinicianAccounts from "../../../src/components/clinicians/ClinicianAccounts.jsx";
import { listClinicians, revokeClinician } from "../../../src/services/authService.js";

// Test Helpers
import {
  ADA,
  deleteCard,
  editCard,
  GRACE,
  renderClinicianAccounts,
  revokeCard,
  setupClinicianTests,
} from "../../testHelpers.jsx";

//#endregion

//#region Mocks & Setup

vi.mock("../../../src/context/AuthContext.jsx");
vi.mock("../../../src/services/authService.js");
vi.mock("../../../src/utils/password.js");

setupClinicianTests();

//#endregion

//#region Tests

// Checks that the clinicians heading, all four operation regions, and loaded clinician rows render.
test("renders the clinicians table and all four operation cards", async () => {
  renderClinicianAccounts([ADA, GRACE]);

  expect(screen.getByRole("heading", { name: "Clinicians" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Create clinician" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Edit clinician" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Revoke clinician" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Delete clinician" })).toBeInTheDocument();
  expect(await screen.findByText("Ada Lovelace")).toBeInTheDocument();
});

// Checks that revoking a selected clinician marks the account revoked, locks editing, and enables deletion.
test("revoking an account unlocks delete for that clinician", async () => {
  const user = userEvent.setup();
  const revokedAda = { ...ADA, is_active: false, revoked_at: "2026-11-29T10:00:00Z" };

  listClinicians
    .mockResolvedValueOnce([ADA])
    .mockResolvedValueOnce([revokedAda]);
  revokeClinician.mockResolvedValue(null);

  render(<ClinicianAccounts />);

  await user.click(await screen.findByText("Ada Lovelace"));
  expect(deleteCard().getByRole("button", { name: "Delete" })).toBeDisabled();

  await user.click(revokeCard().getByRole("button", { name: "Revoke" }));
  await user.click(revokeCard().getByRole("button", { name: "Confirm revoke" }));

  await screen.findByText("revoked");
  expect(editCard().getByLabelText("Full name")).toBeDisabled();
  expect(deleteCard().getByRole("button", { name: "Delete" })).toBeEnabled();
});

//#endregion