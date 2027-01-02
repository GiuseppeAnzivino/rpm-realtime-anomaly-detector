/**
 * TEST SUITE (PATIENT SIMULATION)
 * Description: Integration tests for `PatientSimulation` rendering, patients table, catalog seeding, patient creation, and clinician assignment flows.
 * Responsibility: Verifies presence of the patients table, catalog seed bar, and operation cards, and confirms patients listing/selection/retry, assignment drawer expansion, seeding progress, patient creation, and active clinician dropdown assignment flows.
 * Independence: Uses Vitest, Testing Library, `user-event`, and mocked auth/ingestion modules.
 */

//#region Import

// Testing
import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

// Component & Services Under Test
import PatientSimulation from "../../../src/components/patients/PatientSimulation.jsx";
import { listClinicians } from "../../../src/services/authService.js";
import {
  assignClinicianToPatient,
  createPatient,
  getRecordSeedProgress,
  listAssignmentsForPatient,
  listPatients,
  listRecords,
  seedRecords,
} from "../../../src/services/ingestionService.js";

//#endregion

//#region Fixtures

const PATIENT_A = {
  patient_id: "11111111-2222-3333-4444-555555555555",
  label: "Patient Alpha",
  dataset_source: "mitdb",
  source_record: "100",
  signals: ["MLII", "V5"],
  ingestion_state: "IDLE",
  registered_at: "2026-12-17T10:00:00Z",
};

const PATIENT_B = {
  patient_id: "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
  label: "Patient Beta",
  dataset_source: "mitdb",
  source_record: "101",
  signals: [],
  ingestion_state: "RUNNING",
  registered_at: "2026-12-17T11:30:00Z",
};

const CLINICIAN_ID = "99999999-8888-7777-6666-555555555555";

const CLINICIANS = [
  { user_id: CLINICIAN_ID, full_name: "Dr. Alice Smith", revoked_at: null },
];

//#endregion

//#region Mocks & Setup

vi.mock("../../../src/context/AuthContext.jsx", () => ({
  useAuth: () => ({ accessToken: "test-token", token: "test-token" }),
}));

vi.mock("../../../src/services/authService.js", () => ({
  listClinicians: vi.fn(),
}));

vi.mock("../../../src/services/ingestionService.js", () => ({
  assignClinicianToPatient: vi.fn(),
  createPatient: vi.fn(),
  listAssignmentsForPatient: vi.fn(),
  listPatients: vi.fn(),
  listRecords: vi.fn(),
  seedRecords: vi.fn(),
  getRecordSeedProgress: vi.fn(),
}));

beforeEach(() => {
  vi.clearAllMocks();
  listClinicians.mockResolvedValue(CLINICIANS);
  listPatients.mockResolvedValue([]);
  listAssignmentsForPatient.mockResolvedValue({ assignments: [] });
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
  test("renders the patients table, catalog seed bar, and ingestion operation cards", async () => {
    render(<PatientSimulation />);

    expect(screen.getByRole("heading", { name: "Patients" })).toBeInTheDocument();
    expect(await screen.findByText("No patients yet.")).toBeInTheDocument();
    expect(
      screen.getByRole("region", { name: "Dataset catalog seeding" })
    ).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Register patient" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Assign patient" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Replay settings" })).toBeInTheDocument();
  });

  // Checks that a loading indicator appears while fetching patients and resolves to rows.
  test("shows a loading message and then renders patient rows", async () => {
    let resolvePatients;
    listPatients.mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolvePatients = resolve;
        })
    );

    render(<PatientSimulation />);

    expect(screen.getByText("Loading patients...")).toBeInTheDocument();

    await act(async () => {
      resolvePatients([PATIENT_A, PATIENT_B]);
    });

    expect(listPatients).toHaveBeenCalledWith("test-token");
    const alphaRow = (await screen.findByText("Patient Alpha")).closest("tr");
    expect(alphaRow).toBeInTheDocument();
    expect(within(alphaRow).getByText("11111111")).toBeInTheDocument();
    expect(within(alphaRow).getByText("MLII, V5")).toBeInTheDocument();
    expect(within(alphaRow).getByText("idle")).toBeInTheDocument();
    expect(screen.getByText("Patient Beta")).toBeInTheDocument();
    expect(screen.queryByText("Loading patients...")).not.toBeInTheDocument();
  });

  // Checks that clicking a patient row marks it as selected.
  test("selects a patient row when clicked", async () => {
    const user = userEvent.setup();
    listPatients.mockResolvedValue([PATIENT_A, PATIENT_B]);

    render(<PatientSimulation />);

    const row = (await screen.findByText("Patient Alpha")).closest("tr");
    expect(row).not.toHaveClass("selected");

    await user.click(row);

    expect(row).toHaveClass("selected");
  });

  // Checks that expanding clinician assignments displays prefetched clinicians without selecting the row.
  test("expands prefetched clinician assignments for a patient row", async () => {
    const user = userEvent.setup();
    listPatients.mockResolvedValue([PATIENT_A]);
    listAssignmentsForPatient.mockResolvedValueOnce({
      assignments: [
        {
          patient_id: PATIENT_A.patient_id,
          clinician_id: CLINICIAN_ID,
          assigned_at: "2026-12-18T09:00:00Z",
        },
      ],
    });

    render(<PatientSimulation />);

    const toggleButton = await screen.findByRole("button", {
      name: "Clinicians (1)",
    });
    await user.click(toggleButton);

    expect(await screen.findByText("Dr. Alice Smith")).toBeInTheDocument();
    expect(
      screen.getByText("Patient Alpha").closest("tr")
    ).not.toHaveClass("selected");
  });

  // Checks that selecting a patient enables assignment and submits selected clinician from dropdown to assignClinicianToPatient.
  test("assigns a clinician from dropdown to the selected patient and displays feedback", async () => {
    const user = userEvent.setup();
    listPatients.mockResolvedValue([PATIENT_A, PATIENT_B]);
    assignClinicianToPatient.mockResolvedValue({
      patient_id: PATIENT_A.patient_id,
      clinician_id: CLINICIAN_ID,
    });

    render(<PatientSimulation />);

    const assignSection = within(
      screen.getByRole("region", { name: "Assign patient" })
    );
    const clinicianSelect = await assignSection.findByLabelText(/^clinician$/i);
    expect(clinicianSelect).toBeDisabled();

    const row = (await screen.findByText("Patient Alpha")).closest("tr");
    await user.click(row);

    await vi.waitFor(() => {
      expect(clinicianSelect).toBeEnabled();
    });
    expect(
      assignSection.getByText("Selected patient: Patient Alpha")
    ).toBeInTheDocument();

    await user.selectOptions(clinicianSelect, CLINICIAN_ID);
    await user.click(assignSection.getByRole("button", { name: /^assign$/i }));

    expect(assignClinicianToPatient).toHaveBeenCalledTimes(1);
    expect(assignClinicianToPatient).toHaveBeenCalledWith(
      "test-token",
      PATIENT_A.patient_id,
      CLINICIAN_ID
    );
    expect(await assignSection.findByRole("status")).toHaveTextContent(
      CLINICIAN_ID
    );
  });

  // Checks error alert messages across failure statuses when loading patients.
  test.each([
    [401, /session|expired|unauthorized/i],
    [403, /permission|forbidden/i],
    [0, /reach|network|server|load patients/i],
    [500, /unable to load patients|server|error/i],
  ])("shows an error alert when listing patients fails with status %i", async (status, matcher) => {
    listPatients.mockRejectedValue(Object.assign(new Error("Request failed"), { status }));

    render(<PatientSimulation />);

    expect(await screen.findByRole("alert")).toHaveTextContent(matcher);
  });

  // Checks that clicking Retry after a patient load failure re-fetches and renders rows.
  test("retries loading patients when Retry is clicked", async () => {
    const user = userEvent.setup();
    listPatients
      .mockRejectedValueOnce(Object.assign(new Error("Network error"), { status: 0 }))
      .mockResolvedValue([PATIENT_A]);

    render(<PatientSimulation />);

    await screen.findByRole("alert");
    await user.click(screen.getByRole("button", { name: "Retry" }));

    expect(await screen.findByText("Patient Alpha")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(listPatients).toHaveBeenCalledTimes(2);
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
    await user.click(
      registerSection.getByRole("button", { name: /register/i })
    );

    expect(
      await registerSection.findByText(/duplicate/i)
    ).toBeInTheDocument();
  });
});

//#endregion
