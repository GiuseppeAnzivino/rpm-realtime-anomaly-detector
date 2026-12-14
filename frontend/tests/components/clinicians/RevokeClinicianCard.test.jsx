import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import ClinicianAccounts from "../../../src/components/clinicians/ClinicianAccounts.jsx";
import { listClinicians, revokeClinician } from "../../../src/services/authService.js";
import {
  ADA,
  editCard,
  GRACE,
  renderAndSelectAda,
  renderClinicianAccounts,
  revokeCard,
  setupClinicianTests,
} from "../../testHelpers.jsx";

vi.mock("../../../src/context/AuthContext.jsx");
vi.mock("../../../src/services/authService.js");
vi.mock("../../../src/utils/password.js");

setupClinicianTests();

test("revoking asks for confirmation before calling the backend", async () => {
  const user = userEvent.setup();
  await renderAndSelectAda(user);

  await user.click(revokeCard().getByRole("button", { name: "Revoke" }));

  expect(revokeCard().getByText("Revoke Ada Lovelace? This cannot be undone.")).toBeInTheDocument();
  expect(revokeCard().getByRole("button", { name: "Confirm revoke" })).toBeEnabled();
  expect(revokeCard().queryByRole("button", { name: "Revoke" })).not.toBeInTheDocument();
  expect(revokeClinician).not.toHaveBeenCalled();
});

test("cancelling the confirmation does not revoke", async () => {
  const user = userEvent.setup();
  await renderAndSelectAda(user);
  await user.click(revokeCard().getByRole("button", { name: "Revoke" }));

  await user.click(revokeCard().getByRole("button", { name: "Cancel" }));

  expect(revokeCard().getByRole("button", { name: "Revoke" })).toBeEnabled();
  expect(revokeCard().queryByRole("button", { name: "Confirm revoke" })).not.toBeInTheDocument();
  expect(revokeClinician).not.toHaveBeenCalled();
});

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

test("a revoked clinician cannot be revoked again", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([GRACE]);

  await user.click(await screen.findByText("Grace Hopper"));

  expect(revokeCard().getByText("This account is already revoked.")).toBeInTheDocument();
  expect(revokeCard().getByRole("button", { name: "Revoke" })).toBeDisabled();
});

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

test("selecting another row closes the revoke confirmation", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([ADA, { ...GRACE, revoked_at: null, is_active: true }]);
  await user.click(await screen.findByText("Ada Lovelace"));
  await user.click(revokeCard().getByRole("button", { name: "Revoke" }));

  await user.click(screen.getByText("Grace Hopper"));

  expect(revokeCard().queryByRole("button", { name: "Confirm revoke" })).not.toBeInTheDocument();
  expect(revokeCard().getByRole("button", { name: "Revoke" })).toBeEnabled();
});