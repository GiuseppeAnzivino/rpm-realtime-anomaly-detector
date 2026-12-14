import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import ClinicianAccounts from "../../../src/components/clinicians/ClinicianAccounts.jsx";
import { listClinicians, revokeClinician } from "../../../src/services/authService.js";
import {
  ADA,
  deleteCard,
  editCard,
  GRACE,
  renderClinicianAccounts,
  revokeCard,
  setupClinicianTests,
} from "../../testHelpers.jsx";

vi.mock("../../../src/context/AuthContext.jsx");
vi.mock("../../../src/services/authService.js");
vi.mock("../../../src/utils/password.js");

setupClinicianTests();

test("renders the clinicians table and all four operation cards", async () => {
  renderClinicianAccounts([ADA, GRACE]);

  expect(screen.getByRole("heading", { name: "Clinicians" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Create clinician" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Edit clinician" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Revoke clinician" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Delete clinician" })).toBeInTheDocument();
  expect(await screen.findByText("Ada Lovelace")).toBeInTheDocument();
});

test("revoking an account unlocks delete for that clinician", async () => {
  const user = userEvent.setup();
  const revokedAda = { ...ADA, is_active: false, revoked_at: "2026-11-29T10:00:00Z" };

  listClinicians
    .mockResolvedValueOnce([ADA])
    .mockResolvedValueOnce([revokedAda]);
  revokeClinician.mockResolvedValue(null);

  render(<ClinicianAccounts />);

  await user.click(await screen.findByText("Ada Lovelace"));
  expect(deleteCard().getByRole("button", { name: "Delete" })).toBeDisabled();

  await user.click(revokeCard().getByRole("button", { name: "Revoke" }));
  await user.click(revokeCard().getByRole("button", { name: "Confirm revoke" }));

  await screen.findByText("revoked");
  expect(editCard().getByLabelText("Full name")).toBeDisabled();
  expect(deleteCard().getByRole("button", { name: "Delete" })).toBeEnabled();
});