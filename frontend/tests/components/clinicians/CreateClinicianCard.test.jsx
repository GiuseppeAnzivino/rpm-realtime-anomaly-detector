import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import ClinicianAccounts from "../../../src/components/clinicians/ClinicianAccounts.jsx";
import { createClinician, listClinicians } from "../../../src/services/authService.js";
import {
  ADA,
  createCard,
  fillCreateForm,
  renderClinicianAccounts,
  setupClinicianTests,
} from "../../testHelpers.jsx";

vi.mock("../../../src/context/AuthContext.jsx");
vi.mock("../../../src/services/authService.js");
vi.mock("../../../src/utils/password.js");

setupClinicianTests();

test("generates a password for the create form", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([]);
  await screen.findByText("No clinicians yet.");

  await user.click(createCard().getByRole("button", { name: "Generate password" }));

  expect(createCard().getByLabelText("Password")).toHaveValue("Generated-Pass-16");
});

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

test("asks for a generated password before creating", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([]);
  await screen.findByText("No clinicians yet.");
  const card = await fillCreateForm(user, { generate: false });

  await user.click(card.getByRole("button", { name: "Create" }));

  expect(card.getByRole("alert")).toHaveTextContent("Generate a password first");
  expect(createClinician).not.toHaveBeenCalled();
});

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