/**
 * TEST SUITE (REVOKE CLINICIAN CARD)
 * Description: Integration tests for revoking active clinician accounts, confirmation flow, error handling, and row switching.
 * Responsibility: Verifies confirmation prompt and cancellation, list reload and revoked status update on confirm, already-revoked guard, HTTP/network error alerts, pending button states, and confirmation reset on row change.
 * Independence: Uses Vitest, Testing Library, `user-event`, shared clinician test helpers, and mocked auth/service/password modules.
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
  editCard,
  GRACE,
  renderAndSelectAda,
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

// Checks that clicking Revoke asks for confirmation before calling revokeClinician.
test("revoking asks for confirmation before calling the backend", async () => {
  const user = userEvent.setup();
  await renderAndSelectAda(user);

  await user.click(revokeCard().getByRole("button", { name: "Revoke" }));

  expect(revokeCard().getByText("Revoke Ada Lovelace? This cannot be undone.")).toBeInTheDocument();
  expect(revokeCard().getByRole("button", { name: "Confirm revoke" })).toBeEnabled();
  expect(revokeCard().queryByRole("button", { name: "Revoke" })).not.toBeInTheDocument();
  expect(revokeClinician).not.toHaveBeenCalled();
});

// Checks that cancelling the revocation confirmation restores Revoke without calling the backend.
test("cancelling the confirmation does not revoke", async () => {
  const user = userEvent.setup();
  await renderAndSelectAda(user);
  await user.click(revokeCard().getByRole("button", { name: "Revoke" }));

  await user.click(revokeCard().getByRole("button", { name: "Cancel" }));

  expect(revokeCard().getByRole("button", { name: "Revoke" })).toBeEnabled();
  expect(revokeCard().queryByRole("button", { name: "Confirm revoke" })).not.toBeInTheDocument();
  expect(revokeClinician).not.toHaveBeenCalled();
});

// Checks that confirming revocation calls revokeClinician, reloads the list, marks status revoked, and disables editing.
test("confirming revokes the clinician and reloads the list", async () => {
  const user = userEvent.setup();
  const revokedAda = { ...ADA, is_active: false, revoked_at: "2026-11-29T10:00:00Z" };

  listClinicians
    .mockResolvedValueOnce([ADA])
    .mockResolvedValueOnce([revokedAda]);
  revokeClinician.mockResolvedValue(null);

  render(<ClinicianAccounts />);
  await user.click(await screen.findByText("Ada Lovelace"));
  await user.click(revokeCard().getByRole("button", { name: "Revoke" }));

  await user.click(revokeCard().getByRole("button", { name: "Confirm revoke" }));

  expect(revokeClinician).toHaveBeenCalledWith("tok", ADA.user_id);
  expect(await screen.findByText("revoked")).toBeInTheDocument();
  expect(listClinicians).toHaveBeenCalledTimes(2);
  expect(revokeCard().getByRole("status")).toHaveTextContent("Clinician Ada Lovelace revoked.");
  expect(revokeCard().getByRole("button", { name: "Revoke" })).toBeDisabled();
  expect(editCard().getByLabelText("Full name")).toBeDisabled();
});

// Checks that selecting an already revoked clinician displays a notice and keeps Revoke disabled.
test("a revoked clinician cannot be revoked again", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([GRACE]);

  await user.click(await screen.findByText("Grace Hopper"));

  expect(revokeCard().getByText("This account is already revoked.")).toBeInTheDocument();
  expect(revokeCard().getByRole("button", { name: "Revoke" })).toBeDisabled();
});

// Checks error alerts across 401, 403, 404, network (0), and 500 statuses without reloading the list.
test.each([
  [401, "Your session has expired"],
  [403, "do not have permission to revoke"],
  [404, "Clinician not found"],
  [0, "Unable to reach the server"],
  [500, "Unable to revoke the clinician"],
])("shows a revoke error for status %i", async (status, text) => {
  const user = userEvent.setup();
  revokeClinician.mockRejectedValue({ status });
  await renderAndSelectAda(user);
  await user.click(revokeCard().getByRole("button", { name: "Revoke" }));

  await user.click(revokeCard().getByRole("button", { name: "Confirm revoke" }));

  expect(await revokeCard().findByRole("alert")).toHaveTextContent(text);
  expect(revokeCard().getByRole("button", { name: "Revoke" })).toBeEnabled();
  expect(listClinicians).toHaveBeenCalledTimes(1);
});

// Checks that Confirm revoke and Cancel are disabled with "Revoking..." while the request is in progress.
test("disables the revoke buttons while the request is in progress", async () => {
  const user = userEvent.setup();
  let finish;
  revokeClinician.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
  await renderAndSelectAda(user);
  await user.click(revokeCard().getByRole("button", { name: "Revoke" }));

  await user.click(revokeCard().getByRole("button", { name: "Confirm revoke" }));

  expect(revokeCard().getByRole("button", { name: "Revoking..." })).toBeDisabled();
  expect(revokeCard().getByRole("button", { name: "Cancel" })).toBeDisabled();
  finish(null);
  expect(await revokeCard().findByRole("status")).toBeInTheDocument();
});

// Checks that selecting another row dismisses an open revocation confirmation prompt.
test("selecting another row closes the revoke confirmation", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([ADA, { ...GRACE, revoked_at: null, is_active: true }]);
  await user.click(await screen.findByText("Ada Lovelace"));
  await user.click(revokeCard().getByRole("button", { name: "Revoke" }));

  await user.click(screen.getByText("Grace Hopper"));

  expect(revokeCard().queryByRole("button", { name: "Confirm revoke" })).not.toBeInTheDocument();
  expect(revokeCard().getByRole("button", { name: "Revoke" })).toBeEnabled();
});

//#endregion