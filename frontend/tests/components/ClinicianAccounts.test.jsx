import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import ClinicianAccounts from "../../src/components/ClinicianAccounts.jsx";

const ACTIVE = {
  user_id: "11111111-aaaa-bbbb-cccc-000000000001",
  email: "rossi@example.com",
  full_name: "Mario Rossi",
  role: "clinician",
  is_active: true,
  revoked_at: null,
};
const REVOKED = {
  user_id: "22222222-aaaa-bbbb-cccc-000000000002",
  email: "bianchi@example.com",
  full_name: "Anna Bianchi",
  role: "clinician",
  is_active: false,
  revoked_at: "2026-01-01T12:00:00Z",
};
const DISABLED = {
  user_id: "33333333-aaaa-bbbb-cccc-000000000003",
  email: "verdi@example.com",
  full_name: "Luca Verdi",
  role: "clinician",
  is_active: false,
  revoked_at: null,
};

function rowOf(name) {
  return screen.getByText(name).closest("tr");
}

afterEach(cleanup);

test("shows an empty message when there are no clinicians", () => {
  render(<ClinicianAccounts />);

  expect(screen.getByText("No clinicians yet.")).toBeTruthy();
});

test("shows the table columns", () => {
  render(<ClinicianAccounts />);

  const headers = screen.getAllByRole("columnheader").map((header) => header.textContent);
  expect(headers).toEqual(["Name", "Email", "ID", "Status", "Created", "Revoked"]);
});

test("shows one card for each operation", () => {
  render(<ClinicianAccounts />);

  for (const title of [
    "Create clinician",
    "Edit clinician",
    "Revoke clinician",
    "Retention period",
    "Purge now",
  ]) {
    expect(screen.getByRole("heading", { level: 3, name: title })).toBeTruthy();
  }
});

test("lists the clinicians with name, email and shortened id", () => {
  render(<ClinicianAccounts clinicians={[ACTIVE]} />);

  const row = within(rowOf("Mario Rossi"));
  expect(row.getByText("rossi@example.com")).toBeTruthy();
  expect(row.getByText("11111111")).toBeTruthy();
  expect(row.getByText("11111111").getAttribute("title")).toBe(ACTIVE.user_id);
});

test("shows the status of each account", () => {
  render(<ClinicianAccounts clinicians={[ACTIVE, REVOKED, DISABLED]} />);

  expect(within(rowOf("Mario Rossi")).getByText("active")).toBeTruthy();
  expect(within(rowOf("Anna Bianchi")).getByText("revoked")).toBeTruthy();
  expect(within(rowOf("Luca Verdi")).getByText("disabled")).toBeTruthy();
});

test("shows a dash when a date is missing and a date when it is present", () => {
  render(<ClinicianAccounts clinicians={[ACTIVE, REVOKED]} />);

  const activeCells = within(rowOf("Mario Rossi")).getAllByRole("cell");
  const revokedCells = within(rowOf("Anna Bianchi")).getAllByRole("cell");
  // columns: name, email, id, status, created, revoked
  expect(activeCells[5].textContent).toBe("—");
  expect(revokedCells[5].textContent).not.toBe("—");
});

test("edit and revoke are disabled until a clinician is selected", () => {
  render(<ClinicianAccounts clinicians={[ACTIVE]} />);

  expect(screen.getByRole("button", { name: "Save changes" }).disabled).toBe(true);
  expect(screen.getByRole("button", { name: "Revoke" }).disabled).toBe(true);
  expect(screen.getAllByText("Select a clinician in the table.")).toHaveLength(2);
});

test("selecting a row enables edit and revoke and highlights the row", () => {
  render(<ClinicianAccounts clinicians={[ACTIVE, REVOKED]} />);

  fireEvent.click(rowOf("Mario Rossi"));

  expect(screen.getByRole("button", { name: "Save changes" }).disabled).toBe(false);
  expect(screen.getByRole("button", { name: "Revoke" }).disabled).toBe(false);
  expect(screen.getAllByText("Selected: Mario Rossi")).toHaveLength(2);
  expect(rowOf("Mario Rossi").className).toBe("selected");
  expect(rowOf("Anna Bianchi").className).toBe("");
});

test("selecting another row moves the selection", () => {
  render(<ClinicianAccounts clinicians={[ACTIVE, REVOKED]} />);

  fireEvent.click(rowOf("Mario Rossi"));
  fireEvent.click(rowOf("Anna Bianchi"));

  expect(screen.getAllByText("Selected: Anna Bianchi")).toHaveLength(2);
  expect(rowOf("Mario Rossi").className).toBe("");
  expect(rowOf("Anna Bianchi").className).toBe("selected");
});

test("passwords are read-only and the generate buttons are disabled for now", () => {
  render(<ClinicianAccounts />);

  const create = screen.getByLabelText("Password");
  const update = screen.getByLabelText("New password");
  expect(create.readOnly).toBe(true);
  expect(update.readOnly).toBe(true);

  const generators = screen.getAllByRole("button", { name: "Generate password" });
  expect(generators).toHaveLength(2);
  expect(generators.every((button) => button.disabled)).toBe(true);
});

test("submitting a form does not reload the page", () => {
  render(<ClinicianAccounts />);

  const notPrevented = fireEvent.submit(screen.getByRole("button", { name: "Create" }));

  // fireEvent returns false when the default action was prevented
  expect(notPrevented).toBe(false);
});

test("the retention field accepts an empty value, meaning disabled", () => {
  render(<ClinicianAccounts />);

  const days = screen.getByLabelText("Days to keep revoked accounts");
  expect(days.value).toBe("");
  expect(days.getAttribute("placeholder")).toBe("Disabled");
});