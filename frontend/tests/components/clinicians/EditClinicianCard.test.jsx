import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { listClinicians, updateClinician } from "../../../src/services/authService.js";
import {
  ADA,
  editCard,
  GRACE,
  renderAndSelectAda,
  renderClinicianAccounts,
  setupClinicianTests,
} from "../../testHelpers.jsx";

vi.mock("../../../src/context/AuthContext.jsx");
vi.mock("../../../src/services/authService.js");
vi.mock("../../../src/utils/password.js");

setupClinicianTests();

test("the edit form is disabled until a clinician is selected", async () => {
  renderClinicianAccounts([ADA]);
  await screen.findByText("Ada Lovelace");

  const card = editCard();

  expect(card.getByLabelText("Full name")).toBeDisabled();
  expect(card.getByLabelText("Email")).toBeDisabled();
  expect(card.getByRole("button", { name: "Generate password" })).toBeDisabled();
  expect(card.getByRole("button", { name: "Save changes" })).toBeDisabled();
});

test("selecting a row fills the edit form", async () => {
  const user = userEvent.setup();

  const card = await renderAndSelectAda(user);

  expect(card.getByLabelText("Full name")).toHaveValue("Ada Lovelace");
  expect(card.getByLabelText("Email")).toHaveValue("ada@example.com");
  expect(card.getByLabelText("New password")).toHaveValue("");
  expect(card.getByRole("button", { name: "Generate password" })).toBeEnabled();
});

test("generates a new password for the edit form", async () => {
  const user = userEvent.setup();
  const card = await renderAndSelectAda(user);

  await user.click(card.getByRole("button", { name: "Generate password" }));

  expect(card.getByLabelText("New password")).toHaveValue("Generated-Pass-16");
});

test("a revoked clinician cannot be edited", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([GRACE]);

  await user.click(await screen.findByText("Grace Hopper"));

  const card = editCard();
  expect(card.getByText("A revoked account cannot be modified.")).toBeInTheDocument();
  expect(card.getByLabelText("Full name")).toBeDisabled();
  expect(card.getByRole("button", { name: "Generate password" })).toBeDisabled();
  expect(card.getByRole("button", { name: "Save changes" })).toBeDisabled();
});

test("saves only the changed name and reloads the list", async () => {
  const user = userEvent.setup();
  listClinicians
    .mockResolvedValueOnce([ADA])
    .mockResolvedValueOnce([{ ...ADA, full_name: "Ada King" }]);
  updateClinician.mockResolvedValue({ ...ADA, full_name: "Ada King" });

  const card = await renderAndSelectAda(user);
  await user.clear(card.getByLabelText("Full name"));
  await user.type(card.getByLabelText("Full name"), "Ada King");

  await user.click(card.getByRole("button", { name: "Save changes" }));

  expect(updateClinician).toHaveBeenCalledWith("tok", ADA.user_id, {
    fullName: "Ada King",
  });
  expect(await screen.findByRole("cell", { name: "Ada King" })).toBeInTheDocument();
  expect(listClinicians).toHaveBeenCalledTimes(2);
  expect(card.getByRole("status")).toHaveTextContent("ada@example.com updated");
  expect(card.getByRole("status")).not.toHaveTextContent("New password");
});

test("saves a new email and shows the new password once", async () => {
  const user = userEvent.setup();
  updateClinician.mockResolvedValue(ADA);
  const card = await renderAndSelectAda(user);
  await user.clear(card.getByLabelText("Email"));
  await user.type(card.getByLabelText("Email"), "new@example.com");
  await user.click(card.getByRole("button", { name: "Generate password" }));

  await user.click(card.getByRole("button", { name: "Save changes" }));

  expect(updateClinician).toHaveBeenCalledWith("tok", ADA.user_id, {
    email: "new@example.com",
    password: "Generated-Pass-16",
  });
  expect(await card.findByRole("status")).toHaveTextContent("Generated-Pass-16");
  expect(card.getByLabelText("New password")).toHaveValue("");
});

test("does not call the backend when nothing changed", async () => {
  const user = userEvent.setup();
  const card = await renderAndSelectAda(user);

  await user.click(card.getByRole("button", { name: "Save changes" }));

  expect(card.getByRole("alert")).toHaveTextContent("Nothing to change");
  expect(updateClinician).not.toHaveBeenCalled();
});

test.each([
  [401, undefined, "Your session has expired"],
  [403, undefined, "do not have permission to edit"],
  [404, undefined, "Clinician not found"],
  [409, undefined, "conflicts with an existing account"],
  [409, "A user with this email already exists", "already exists"],
  [422, undefined, "Check the name, the email and the password"],
  [0, undefined, "Unable to reach the server"],
  [500, undefined, "Unable to save the changes"],
])("shows an edit error for status %i and keeps the form", async (status, message, text) => {
  const user = userEvent.setup();
  updateClinician.mockRejectedValue({ status, message });
  const card = await renderAndSelectAda(user);
  await user.click(card.getByRole("button", { name: "Generate password" }));

  await user.click(card.getByRole("button", { name: "Save changes" }));

  expect(await card.findByRole("alert")).toHaveTextContent(text);
  expect(card.getByLabelText("New password")).toHaveValue("Generated-Pass-16");
  expect(card.getByRole("button", { name: "Save changes" })).toBeEnabled();
  expect(listClinicians).toHaveBeenCalledTimes(1);
});

test("disables the save button while the request is in progress", async () => {
  const user = userEvent.setup();
  let finish;
  updateClinician.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
  const card = await renderAndSelectAda(user);
  await user.click(card.getByRole("button", { name: "Generate password" }));

  await user.click(card.getByRole("button", { name: "Save changes" }));

  expect(card.getByRole("button", { name: "Saving..." })).toBeDisabled();
  finish(ADA);
  expect(await card.findByRole("button", { name: "Save changes" })).toBeEnabled();
});

test("selecting another row replaces the edit form data", async () => {
  const user = userEvent.setup();
  renderClinicianAccounts([ADA, { ...GRACE, revoked_at: null, is_active: true }]);
  await user.click(await screen.findByText("Ada Lovelace"));
  await user.click(editCard().getByRole("button", { name: "Generate password" }));

  await user.click(screen.getByText("Grace Hopper"));

  expect(editCard().getByLabelText("Full name")).toHaveValue("Grace Hopper");
  expect(editCard().getByLabelText("Email")).toHaveValue("grace@example.com");
  expect(editCard().getByLabelText("New password")).toHaveValue("");
});