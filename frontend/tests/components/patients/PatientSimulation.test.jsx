/**
- TEST SUITE (PATIENT SIMULATION)
- Description: Integration tests for `PatientSimulation` rendering and patient creation flow.
- Responsibility: Verifies presence of the patients table and operation cards, and confirms creating a patient sends the expected payload and handles errors.
- Independence: Uses Vitest, Testing Library, `user-event`, and mocked auth/ingestion modules.
 */

//#region Import

// Testing
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";

// Component & Services Under Test
import PatientSimulation from "../../../src/components/patients/PatientSimulation.jsx";
import { createPatient } from "../../../src/services/ingestionService.js";

//#endregion

//#region Mocks & Setup

vi.mock("../../../src/context/AuthContext.jsx", () => ({
  useAuth: () => ({ accessToken: "test-token", token: "test-token" }),
}));

vi.mock("../../../src/services/ingestionService.js", () => ({
  createPatient: vi.fn(),
}));

beforeEach(() => {
  vi.clearAllMocks();
});

//#endregion

//#region Tests

// Groups integration tests for PatientSimulation.
describe("PatientSimulation", () => {
  // Checks that the patients heading and the operation cards render.
  test("renders the patients table and ingestion operation cards", () => {
    render(<PatientSimulation />);

    expect(screen.getByRole("heading", { name: "Patients" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Register patient" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Assign patient" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Replay settings" })).toBeInTheDocument();
  });

  // Checks that submitting the register form creates a patient in IDLE state and shows feedback.
  test("registers a patient and displays success feedback", async () => {
    const user = userEvent.setup();

    createPatient.mockResolvedValue({
      patient: { id: "pat-1", label: "P-004", record: "mitdb/100" },
      state: "IDLE",
    });

    render(<PatientSimulation />);

    const registerSection = within(
      screen.getByRole("region", { name: "Register patient" })
    );

    await user.type(
      screen.getByRole("textbox", { name: /patient identifier/i }),
      "P-004"
    );
    await user.selectOptions(screen.getByLabelText(/dataset/i), "mitdb");
    await user.selectOptions(screen.getByLabelText(/record/i), "mitdb/100");
    await user.click(
      registerSection.getByRole("button", { name: /register/i })
    );

    expect(createPatient).toHaveBeenCalledTimes(1);
    expect(createPatient).toHaveBeenCalledWith(
      "test-token",
      expect.objectContaining({
        label: "P-004",
        record: "mitdb/100",
        signals: ["MLII", "V5"],
      })
    );
    expect(await screen.findByText(/IDLE/i)).toBeInTheDocument();
  });

  // Checks that duplicate patient (409) displays a clear error message.
  test("displays an error message when patient identifier already exists", async () => {
    const user = userEvent.setup();
    const conflictError = Object.assign(new Error("Duplicate"), { status: 409 });

    createPatient.mockRejectedValue(conflictError);

    render(<PatientSimulation />);

    await user.type(
      screen.getByRole("textbox", { name: /patient identifier/i }),
      "P-001"
    );
    await user.selectOptions(screen.getByLabelText(/dataset/i), "mitdb");
    await user.selectOptions(screen.getByLabelText(/record/i), "mitdb/100");
    await user.click(screen.getByRole("button", { name: /register/i }));

    expect(
      await screen.findByText(/duplicate/i)
    ).toBeInTheDocument();
  });
});

//#endregion