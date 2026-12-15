/**
 * TEST SUITE (CLINICIAN TABLE)
 * Description: Integration tests for clinicians table rendering, loading/empty/error states, retry flow, and row selection.
 * Responsibility: Verifies loading indicator, token-scoped fetch, active/revoked status badges, empty state, HTTP/network error alerts, retry behavior, and selection state updates.
 * Independence: Uses Vitest, Testing Library, `user-event`, shared clinician test helpers, and mocked auth/service/password modules.
 */

//#region Import

// Testing
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

// Component & Service Under Test
import ClinicianAccounts from "../../../src/components/clinicians/ClinicianAccounts.jsx";
import { listClinicians } from "../../../src/services/authService.js";

// Test Helpers
import {
  ADA,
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

// Checks that a loading state appears while fetching and is replaced by rendered clinician rows.
test("shows a loading message and then the clinicians", async () => {
  renderClinicianAccounts([ADA, GRACE]);

  expect(screen.getByText("Loading clinicians...")).toBeInTheDocument();
  expect(await screen.findByText("Ada Lovelace")).toBeInTheDocument();
  expect(screen.getByText("grace@example.com")).toBeInTheDocument();
  expect(screen.getByText("11111111")).toBeInTheDocument();
  expect(screen.queryByText("Loading clinicians...")).not.toBeInTheDocument();
});

// Checks that listClinicians is called with the active access token.
test("loads the list with the access token", async () => {
  renderClinicianAccounts([]);

  await screen.findByText("No clinicians yet.");

  expect(listClinicians).toHaveBeenCalledWith("tok");
});

// Checks that active and revoked status labels render for each clinician.
test("shows the status of each clinician", async () => {
  renderClinicianAccounts([ADA, GRACE]);

  await screen.findByText("Ada Lovelace");

  expect(screen.getByText("active")).toBeInTheDocument();
  expect(screen.getByText("revoked")).toBeInTheDocument();
});

// Checks that an empty state message renders when no clinicians are returned.
test("shows a message when there are no clinicians", async () => {
  renderClinicianAccounts([]);

  expect(await screen.findByText("No clinicians yet.")).toBeInTheDocument();
});

// Checks error alert messages across 401, 403, network (0), and 500 failure statuses.
test.each([
  [401, "Your session has expired"],
  [403, "do not have permission"],
  [0, "Unable to reach the server"],
  [500, "Unable to load clinicians"],
])("shows an error for status %i", async (status, text) => {
  listClinicians.mockRejectedValue({ status });
  render(<ClinicianAccounts />);

  expect(await screen.findByRole("alert")).toHaveTextContent(text);
});

// Checks that clicking Retry triggers a second fetch, clears the error alert, and renders rows.
test("retries loading the list", async () => {
  const user = userEvent.setup();
  listClinicians
    .mockRejectedValueOnce({ status: 0 })
    .mockResolvedValueOnce([ADA]);

  render(<ClinicianAccounts />);
  await screen.findByRole("alert");

  await user.click(screen.getByRole("button", { name: "Retry" }));

  expect(await screen.findByText("Ada Lovelace")).toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(listClinicians).toHaveBeenCalledTimes(2);
});

// Checks that clicking a clinician row updates selection labels and enables edit and revoke actions.
test("selecting a row enables edit and revoke", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([ADA]);
  await screen.findByText("Ada Lovelace");
  expect(screen.getByRole("button", { name: "Save changes" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Revoke" })).toBeDisabled();

  await user.click(screen.getByText("Ada Lovelace"));

  expect(screen.getAllByText("Selected: Ada Lovelace")).toHaveLength(3);
  expect(screen.getByRole("button", { name: "Save changes" })).toBeEnabled();
  expect(screen.getByRole("button", { name: "Revoke" })).toBeEnabled();
  expect(screen.getByRole("button", { name: "Delete" })).toBeDisabled();
});

//#endregion