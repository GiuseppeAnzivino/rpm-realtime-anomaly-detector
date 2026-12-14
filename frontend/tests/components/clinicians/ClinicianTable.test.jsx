import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import ClinicianAccounts from "../../../src/components/clinicians/ClinicianAccounts.jsx";
import { listClinicians } from "../../../src/services/authService.js";
import {
  ADA,
  GRACE,
  renderClinicianAccounts,
  setupClinicianTests,
} from "../../testHelpers.jsx";

vi.mock("../../../src/context/AuthContext.jsx");
vi.mock("../../../src/services/authService.js");
vi.mock("../../../src/utils/password.js");

setupClinicianTests();

test("shows a loading message and then the clinicians", async () => {
  renderClinicianAccounts([ADA, GRACE]);

  expect(screen.getByText("Loading clinicians...")).toBeInTheDocument();
  expect(await screen.findByText("Ada Lovelace")).toBeInTheDocument();
  expect(screen.getByText("grace@example.com")).toBeInTheDocument();
  expect(screen.getByText("11111111")).toBeInTheDocument();
  expect(screen.queryByText("Loading clinicians...")).not.toBeInTheDocument();
});

test("loads the list with the access token", async () => {
  renderClinicianAccounts([]);

  await screen.findByText("No clinicians yet.");

  expect(listClinicians).toHaveBeenCalledWith("tok");
});

test("shows the status of each clinician", async () => {
  renderClinicianAccounts([ADA, GRACE]);

  await screen.findByText("Ada Lovelace");

  expect(screen.getByText("active")).toBeInTheDocument();
  expect(screen.getByText("revoked")).toBeInTheDocument();
});

test("shows a message when there are no clinicians", async () => {
  renderClinicianAccounts([]);

  expect(await screen.findByText("No clinicians yet.")).toBeInTheDocument();
});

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