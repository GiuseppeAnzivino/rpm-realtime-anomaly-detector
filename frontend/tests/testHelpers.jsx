import { render, screen, within } from "@testing-library/react";
import { beforeEach, vi } from "vitest";
import ClinicianAccounts from "../src/components/clinicians/ClinicianAccounts.jsx";
import { useAuth } from "../src/context/AuthContext.jsx";
import { listClinicians } from "../src/services/authService.js";
import { generatePassword } from "../src/utils/password.js";

export const ADA = {
  user_id: "11111111-aaaa-bbbb-cccc-000000000001",
  email: "ada@example.com",
  full_name: "Ada Lovelace",
  role: "clinician",
  is_active: true,
  revoked_at: null,
};

export const GRACE = {
  user_id: "22222222-aaaa-bbbb-cccc-000000000002",
  email: "grace@example.com",
  full_name: "Grace Hopper",
  role: "clinician",
  is_active: false,
  revoked_at: "2026-11-01T10:00:00Z",
};

export function setupClinicianTests() {
  beforeEach(() => {
    vi.resetAllMocks();
    useAuth.mockReturnValue({ accessToken: "tok" });
    generatePassword.mockReturnValue("Generated-Pass-16");
  });
}

export function renderClinicianAccounts(clinicians = []) {
  listClinicians.mockResolvedValue(clinicians);
  return render(<ClinicianAccounts />);
}

export function createCard() {
  return within(screen.getByRole("region", { name: "Create clinician" }));
}

export function editCard() {
  return within(screen.getByRole("region", { name: "Edit clinician" }));
}

export function revokeCard() {
  return within(screen.getByRole("region", { name: "Revoke clinician" }));
}

export function deleteCard() {
  return within(screen.getByRole("region", { name: "Delete clinician" }));
}

export async function fillCreateForm(user, { generate = true } = {}) {
  const card = createCard();
  await user.type(card.getByLabelText("Full name"), "Alan Turing");
  await user.type(card.getByLabelText("Email"), "alan@example.com");
  if (generate) {
    await user.click(card.getByRole("button", { name: "Generate password" }));
  }
  return card;
}

export async function renderAndSelectAda(user) {
  renderClinicianAccounts([ADA]);
  await user.click(await screen.findByText("Ada Lovelace"));
  return editCard();
}