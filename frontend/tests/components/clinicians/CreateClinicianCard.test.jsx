/**
 * TEST SUITE (CREATE CLINICIAN CARD)
 * Description: Integration tests for creating clinician accounts, password generation, validation, error alerts, and loading states.
 * Responsibility: Verifies password generation input, successful creation with list reload and single-shown generated password, missing-password guard, HTTP/network error handling, and submit button disabling during requests.
 * Independence: Uses Vitest, Testing Library, `user-event`, shared clinician test helpers, and mocked auth/service/password modules.
 */

//#region Import

// Testing
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

// Component & Services Under Test
import ClinicianAccounts from "../../../src/components/clinicians/ClinicianAccounts.jsx";
import { createClinician, listClinicians } from "../../../src/services/authService.js";

// Test Helpers
import {
  ADA,
  createCard,
  fillCreateForm,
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

// Checks that clicking Generate password populates the create form password input.
test("generates a password for the create form", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([]);
  await screen.findByText("No clinicians yet.");

  await user.click(createCard().getByRole("button", { name: "Generate password" }));

  expect(createCard().getByLabelText("Password")).toHaveValue("Generated-Pass-16");
});

// Checks that submitting valid data creates the clinician, reloads the list, displays the generated password once, and resets inputs.
test("creates a clinician, reloads the list and shows the password once", async () => {
  const user = userEvent.setup();
  listClinicians
    .mockResolvedValueOnce([])
    .mockResolvedValueOnce([ADA]);
  createClinician.mockResolvedValue(ADA);

  render(<ClinicianAccounts />);
  await screen.findByText("No clinicians yet.");
  const card = await fillCreateForm(user);

  await user.click(card.getByRole("button", { name: "Create" }));

  expect(createClinician).toHaveBeenCalledWith("tok", {
    email: "alan@example.com",
    fullName: "Alan Turing",
    password: "Generated-Pass-16",
  });
  expect(await screen.findByText("Ada Lovelace")).toBeInTheDocument();
  expect(listClinicians).toHaveBeenCalledTimes(2);
  expect(card.getByRole("status")).toHaveTextContent("alan@example.com created");
  expect(card.getByRole("status")).toHaveTextContent("Generated-Pass-16");
  expect(card.getByLabelText("Full name")).toHaveValue("");
  expect(card.getByLabelText("Email")).toHaveValue("");
  expect(card.getByLabelText("Password")).toHaveValue("");
});

// Checks that submitting without a generated password shows an alert and skips createClinician.
test("asks for a generated password before creating", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([]);
  await screen.findByText("No clinicians yet.");
  const card = await fillCreateForm(user, { generate: false });

  await user.click(card.getByRole("button", { name: "Create" }));

  expect(card.getByRole("alert")).toHaveTextContent("Generate a password first");
  expect(createClinician).not.toHaveBeenCalled();
});

// Checks error alerts across 409, 401, 403, 422, network (0), and 500 statuses while preserving form values.
test.each([
  [409, "already exists"],
  [401, "Your session has expired"],
  [403, "do not have permission to create"],
  [422, "Check the name and the email"],
  [0, "Unable to reach the server"],
  [500, "Unable to create the clinician"],
])("shows a create error for status %i and keeps the form", async (status, text) => {
  const user = userEvent.setup();
  renderClinicianAccounts([]);
  createClinician.mockRejectedValue({ status });
  await screen.findByText("No clinicians yet.");
  const card = await fillCreateForm(user);

  await user.click(card.getByRole("button", { name: "Create" }));

  expect(await card.findByRole("alert")).toHaveTextContent(text);
  expect(card.getByLabelText("Email")).toHaveValue("alan@example.com");
  expect(card.getByLabelText("Password")).toHaveValue("Generated-Pass-16");
  expect(card.getByRole("button", { name: "Create" })).toBeEnabled();
  expect(listClinicians).toHaveBeenCalledTimes(1);
});

// Checks that the submit button shows "Creating..." and is disabled while createClinician is pending.
test("disables the create button while the request is in progress", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([]);
  let finish;
  createClinician.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
  await screen.findByText("No clinicians yet.");
  const card = await fillCreateForm(user);

  await user.click(card.getByRole("button", { name: "Create" }));

  expect(card.getByRole("button", { name: "Creating..." })).toBeDisabled();
  finish(ADA);
  expect(await card.findByRole("button", { name: "Create" })).toBeEnabled();
});

//#endregion