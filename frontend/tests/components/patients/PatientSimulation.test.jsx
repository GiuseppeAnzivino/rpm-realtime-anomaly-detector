/**
 * TEST SUITE (PATIENT SIMULATION)
 * Description: Integration tests for `PatientSimulation` rendering, catalog seeding, and patient creation flow.
 * Responsibility: Verifies presence of the patients table, catalog seed bar, and operation cards, and confirms seeding progress and patient creation flows.
 * Independence: Uses Vitest, Testing Library, `user-event`, and mocked auth/ingestion modules.
 */

//#region Import

// Testing
import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

// Component & Services Under Test
import PatientSimulation from "../../../src/components/patients/PatientSimulation.jsx";
import {
  createPatient,
  getRecordSeedProgress,
  listRecords,
  seedRecords,
} from "../../../src/services/ingestionService.js";

//#endregion

//#region Mocks & Setup

vi.mock("../../../src/context/AuthContext.jsx", () => ({
  useAuth: () => ({ accessToken: "test-token", token: "test-token" }),
}));

vi.mock("../../../src/services/ingestionService.js", () => ({
  createPatient: vi.fn(),
  listRecords: vi.fn(),
  seedRecords: vi.fn(),
  getRecordSeedProgress: vi.fn(),
}));

beforeEach(() => {
  vi.clearAllMocks();
  listRecords.mockResolvedValue([
    { record: "100", dataset_source: "mitdb" },
  ]);
  seedRecords.mockResolvedValue({
    status: "running",
    current_source: "mitdb",
    processed: 0,
    total: 2,
    seeded_count: 0,
    skipped_count: 0,
    error: null,
  });
  getRecordSeedProgress.mockResolvedValue({
    status: "completed",
    current_source: null,
    processed: 2,
    total: 2,
    seeded_count: 2,
    skipped_count: 0,
    error: null,
  });
});

afterEach(() => {
  vi.useRealTimers();
});

//#endregion

//#region Tests

// Groups integration tests for PatientSimulation.
describe("PatientSimulation", () => {
  // Checks that the patients heading, catalog seed bar, and operation cards render.
  test("renders the patients table, catalog seed bar, and ingestion operation cards", () => {
    render(<PatientSimulation />);

    expect(screen.getByRole("heading", { name: "Patients" })).toBeInTheDocument();
    expect(
      screen.getByRole("region", { name: "Dataset catalog seeding" })
    ).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Register patient" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Assign patient" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Replay settings" })).toBeInTheDocument();
  });

  // Checks that clicking the seed button starts seeding, polls progress, and completes.
  test("triggers catalog seeding and updates progress until completed", async () => {
    vi.useFakeTimers();

    render(<PatientSimulation />);

    const seedRegion = within(
      screen.getByRole("region", { name: "Dataset catalog seeding" })
    );
    const seedButton = seedRegion.getByRole("button", { name: /seed catalog/i });

    await act(async () => {
      seedButton.click();
      await Promise.resolve();
    });

    expect(seedRecords).toHaveBeenCalledTimes(1);
    expect(seedRecords).toHaveBeenCalledWith("test-token");
    expect(seedRegion.getByRole("progressbar")).toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000);
    });

    expect(getRecordSeedProgress).toHaveBeenCalledWith("test-token");
    expect(seedRegion.getByRole("progressbar").getAttribute("aria-valuenow")).toBe("100");
  });

  // Checks that submitting the register form creates a patient in IDLE state and shows feedback.
  test("registers a patient and displays success feedback", async () => {
    const user = userEvent.setup();

    createPatient.mockResolvedValue({
      patient: { id: "pat-1", label: "P-004", record: "100" },
      state: "IDLE",
    });

    render(<PatientSimulation />);

    const registerSection = within(
      screen.getByRole("region", { name: "Register patient" })
    );

    await user.type(
      registerSection.getByRole("textbox", { name: /patient identifier/i }),
      "P-004"
    );
    await user.selectOptions(registerSection.getByLabelText(/dataset/i), "mitdb");
    await user.selectOptions(registerSection.getByLabelText(/record/i), "100");
    await user.click(
      registerSection.getByRole("button", { name: /register/i })
    );

    expect(createPatient).toHaveBeenCalledTimes(1);
    expect(createPatient).toHaveBeenCalledWith(
      "test-token",
      expect.objectContaining({
        label: "P-004",
        record: "100",
        signals: ["MLII", "V5"],
      })
    );
    expect(await registerSection.findByText("IDLE")).toBeInTheDocument();
  });

  // Checks that duplicate patient (409) displays a clear error message.
  test("displays an error message when patient identifier already exists", async () => {
    const user = userEvent.setup();
    const conflictError = Object.assign(new Error("Duplicate"), { status: 409 });

    createPatient.mockRejectedValue(conflictError);

    render(<PatientSimulation />);

    const registerSection = within(
      screen.getByRole("region", { name: "Register patient" })
    );

    await user.type(
      registerSection.getByRole("textbox", { name: /patient identifier/i }),
      "P-001"
    );
    await user.selectOptions(registerSection.getByLabelText(/dataset/i), "mitdb");
    await user.selectOptions(registerSection.getByLabelText(/record/i), "100");
    await user.click(registerSection.getByRole("button", { name: /register/i }));

    expect(
      await registerSection.findByText(/duplicate/i)
    ).toBeInTheDocument();
  });
});

//#endregion