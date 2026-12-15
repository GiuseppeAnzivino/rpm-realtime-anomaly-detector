/**
 * TEST SUITE (DELETE CLINICIAN CARD)
 * Description: Integration tests for deleting revoked clinician accounts, confirmation flow, error handling, and selection resets.
 * Responsibility: Verifies delete enablement only for revoked accounts, confirmation prompts and cancellation, list reload and selection clearing on delete, HTTP/network error alerts, pending button states, and confirmation reset on row change.
 * Independence: Uses Vitest, Testing Library, `user-event`, shared clinician test helpers, and mocked auth/service/password modules.
 */

//#region Import

// Testing
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

// Services Under Test
import { deleteClinician, listClinicians } from "../../../src/services/authService.js";

// Test Helpers
import {
  ADA,
  deleteCard,
  editCard,
  GRACE,
  renderClinicianAccounts,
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

// Checks that Delete stays disabled until a revoked clinician is selected and shows a warning for active accounts.
test("delete is disabled until a revoked clinician is selected", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([ADA, GRACE]);
  await screen.findByText("Ada Lovelace");
  expect(deleteCard().getByRole("button", { name: "Delete" })).toBeDisabled();

  await user.click(screen.getByText("Ada Lovelace"));

  expect(deleteCard().getByText("Only a revoked account can be deleted.")).toBeInTheDocument();
  expect(deleteCard().getByRole("button", { name: "Delete" })).toBeDisabled();

  await user.click(screen.getByText("Grace Hopper"));

  expect(deleteCard().queryByText("Only a revoked account can be deleted.")).not.toBeInTheDocument();
  expect(deleteCard().getByRole("button", { name: "Delete" })).toBeEnabled();
});

// Checks that clicking Delete opens confirmation controls without calling deleteClinician yet.
test("deleting asks for confirmation before calling the backend", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([GRACE]);
  await user.click(await screen.findByText("Grace Hopper"));

  await user.click(deleteCard().getByRole("button", { name: "Delete" }));

  expect(deleteCard().getByText("Delete Grace Hopper for good?")).toBeInTheDocument();
  expect(deleteCard().getByRole("button", { name: "Confirm delete" })).toBeEnabled();
  expect(deleteCard().queryByRole("button", { name: "Delete" })).not.toBeInTheDocument();
  expect(deleteClinician).not.toHaveBeenCalled();
});

// Checks that cancelling confirmation restores the Delete button and does not call deleteClinician.
test("cancelling the confirmation does not delete", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([GRACE]);
  await user.click(await screen.findByText("Grace Hopper"));
  await user.click(deleteCard().getByRole("button", { name: "Delete" }));

  await user.click(deleteCard().getByRole("button", { name: "Cancel" }));

  expect(deleteCard().getByRole("button", { name: "Delete" })).toBeEnabled();
  expect(deleteCard().queryByRole("button", { name: "Confirm delete" })).not.toBeInTheDocument();
  expect(deleteClinician).not.toHaveBeenCalled();
});

// Checks that confirming deletion removes the clinician, reloads the list, shows status, and resets selection and edit inputs.
test("confirming deletes the clinician, clears the selection and reloads the list", async () => {
  const user = userEvent.setup();
  listClinicians
    .mockResolvedValueOnce([ADA, GRACE])
    .mockResolvedValueOnce([ADA]);
  deleteClinician.mockResolvedValue(null);

  renderClinicianAccounts([ADA, GRACE]);
  await user.click(await screen.findByText("Grace Hopper"));
  await user.click(deleteCard().getByRole("button", { name: "Delete" }));

  await user.click(deleteCard().getByRole("button", { name: "Confirm delete" }));

  expect(deleteClinician).toHaveBeenCalledWith("tok", GRACE.user_id);
  expect(await deleteCard().findByRole("status")).toHaveTextContent("Clinician Grace Hopper deleted.");
  expect(listClinicians).toHaveBeenCalledTimes(2);
  expect(screen.queryByText("Grace Hopper")).not.toBeInTheDocument();
  expect(editCard().getByLabelText("Full name")).toHaveValue("");
  expect(editCard().getByLabelText("Full name")).toBeDisabled();
  expect(deleteCard().getByRole("button", { name: "Delete" })).toBeDisabled();
});

// Checks error alerts across 401, 403, 404, 409, network (0), and 500 statuses while keeping the clinician in the list.
test.each([
  [401, "Your session has expired"],
  [403, "do not have permission to delete"],
  [404, "Clinician not found"],
  [409, "Only a revoked account can be deleted"],
  [0, "Unable to reach the server"],
  [500, "Unable to delete the clinician"],
])("shows a delete error for status %i", async (status, text) => {
  const user = userEvent.setup();
  renderClinicianAccounts([GRACE]);
  deleteClinician.mockRejectedValue({ status });
  await user.click(await screen.findByText("Grace Hopper"));
  await user.click(deleteCard().getByRole("button", { name: "Delete" }));

  await user.click(deleteCard().getByRole("button", { name: "Confirm delete" }));

  expect(await deleteCard().findByRole("alert")).toHaveTextContent(text);
  expect(deleteCard().getByRole("button", { name: "Delete" })).toBeEnabled();
  expect(screen.getByText("Grace Hopper")).toBeInTheDocument();
  expect(listClinicians).toHaveBeenCalledTimes(1);
});

// Checks that Confirm delete and Cancel become disabled with "Deleting..." while the request is pending.
test("disables the delete buttons while the request is in progress", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([GRACE]);
  let finish;
  deleteClinician.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
  await user.click(await screen.findByText("Grace Hopper"));
  await user.click(deleteCard().getByRole("button", { name: "Delete" }));

  await user.click(deleteCard().getByRole("button", { name: "Confirm delete" }));

  expect(deleteCard().getByRole("button", { name: "Deleting..." })).toBeDisabled();
  expect(deleteCard().getByRole("button", { name: "Cancel" })).toBeDisabled();
  finish(null);
  expect(await deleteCard().findByRole("status")).toBeInTheDocument();
});

// Checks that selecting another row closes the open delete confirmation state.
test("selecting another row closes the delete confirmation", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([ADA, GRACE]);
  await user.click(await screen.findByText("Grace Hopper"));
  await user.click(deleteCard().getByRole("button", { name: "Delete" }));

  await user.click(screen.getByText("Ada Lovelace"));

  expect(deleteCard().queryByRole("button", { name: "Confirm delete" })).not.toBeInTheDocument();
  expect(deleteCard().getByRole("button", { name: "Delete" })).toBeDisabled();
});

//#endregion