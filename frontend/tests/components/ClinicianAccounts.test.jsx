import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import ClinicianAccounts from "../../src/components/ClinicianAccounts.jsx";
import { useAuth } from "../../src/context/AuthContext.jsx";
import { createClinician, listClinicians } from "../../src/services/authService.js";
import { generatePassword } from "../../src/utils/password.js";

vi.mock("../../src/context/AuthContext.jsx");
vi.mock("../../src/services/authService.js");
vi.mock("../../src/utils/password.js");

const ADA = {
  user_id: "11111111-aaaa-bbbb-cccc-000000000001",
  email: "ada@example.com",
  full_name: "Ada Lovelace",
  role: "clinician",
  is_active: true,
  revoked_at: null,
};

const GRACE = {
  user_id: "22222222-aaaa-bbbb-cccc-000000000002",
  email: "grace@example.com",
  full_name: "Grace Hopper",
  role: "clinician",
  is_active: false,
  revoked_at: "2026-11-01T10:00:00Z",
};

beforeEach(() => {
  vi.resetAllMocks();
  useAuth.mockReturnValue({ accessToken: "tok" });
  generatePassword.mockReturnValue("Generated-Pass-16");
});

function createCard() {
  return within(screen.getByRole("region", { name: "Create clinician" }));
}

async function fillCreateForm(user, { generate = true } = {}) {
  const card = createCard();
  await user.type(card.getByLabelText("Full name"), "Alan Turing");
  await user.type(card.getByLabelText("Email"), "alan@example.com");
  if (generate) {
    await user.click(card.getByRole("button", { name: "Generate password" }));
  }
  return card;
}

test("shows a loading message and then the clinicians", async () => {
  listClinicians.mockResolvedValue([ADA, GRACE]);
  render(<ClinicianAccounts />);

  expect(screen.getByText("Loading clinicians...")).toBeInTheDocument();
  expect(await screen.findByText("Ada Lovelace")).toBeInTheDocument();
  expect(screen.getByText("grace@example.com")).toBeInTheDocument();
  expect(screen.getByText("11111111")).toBeInTheDocument();
  expect(screen.queryByText("Loading clinicians...")).not.toBeInTheDocument();
});

test("loads the list with the access token", async () => {
  listClinicians.mockResolvedValue([]);
  render(<ClinicianAccounts />);

  await screen.findByText("No clinicians yet.");

  expect(listClinicians).toHaveBeenCalledWith("tok");
});

test("shows the status of each clinician", async () => {
  listClinicians.mockResolvedValue([ADA, GRACE]);
  render(<ClinicianAccounts />);

  await screen.findByText("Ada Lovelace");

  expect(screen.getByText("active")).toBeInTheDocument();
  expect(screen.getByText("revoked")).toBeInTheDocument();
});

test("shows a message when there are no clinicians", async () => {
  listClinicians.mockResolvedValue([]);
  render(<ClinicianAccounts />);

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
  listClinicians.mockResolvedValue([ADA]);
  render(<ClinicianAccounts />);
  await screen.findByText("Ada Lovelace");
  expect(screen.getByRole("button", { name: "Save changes" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Revoke" })).toBeDisabled();

  await user.click(screen.getByText("Ada Lovelace"));

  expect(screen.getAllByText("Selected: Ada Lovelace")).toHaveLength(2);
  expect(screen.getByRole("button", { name: "Save changes" })).toBeEnabled();
  expect(screen.getByRole("button", { name: "Revoke" })).toBeEnabled();
});

test("generates a password for the create form", async () => {
  const user = userEvent.setup();
  listClinicians.mockResolvedValue([]);
  render(<ClinicianAccounts />);
  await screen.findByText("No clinicians yet.");

  await user.click(createCard().getByRole("button", { name: "Generate password" }));

  expect(createCard().getByLabelText("Password")).toHaveValue("Generated-Pass-16");
});

test("the edit form cannot generate a password yet", async () => {
  listClinicians.mockResolvedValue([]);
  render(<ClinicianAccounts />);
  await screen.findByText("No clinicians yet.");

  const editCard = within(screen.getByRole("region", { name: "Edit clinician" }));

  expect(editCard.getByRole("button", { name: "Generate password" })).toBeDisabled();
});

test("creates a clinician, reloads the list and shows the password once", async () => {
  const user = userEvent.setup();
  listClinicians.mockResolvedValueOnce([]).mockResolvedValueOnce([ADA]);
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
  listClinicians.mockResolvedValue([]);
  render(<ClinicianAccounts />);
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
  listClinicians.mockResolvedValue([]);
  createClinician.mockRejectedValue({ status });
  render(<ClinicianAccounts />);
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
  listClinicians.mockResolvedValue([]);
  let finish;
  createClinician.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
  render(<ClinicianAccounts />);
  await screen.findByText("No clinicians yet.");
  const card = await fillCreateForm(user);

  await user.click(card.getByRole("button", { name: "Create" }));

  expect(card.getByRole("button", { name: "Creating..." })).toBeDisabled();
  finish(ADA);
  expect(await card.findByRole("button", { name: "Create" })).toBeEnabled();
});