/**
 * TEST SUITE (USE PATIENTS ORCHESTRATOR HOOK)
 * Description: Integration tests for the `usePatients` hook composing patient listing, registration state, assignment state, catalog records, clinicians list, and catalog seeding state.
 * Responsibility: Verifies initial state defaults, patient, catalog record, and clinician loading, selection and reload delegation, patient creation submission via `createPatient`, clinician assignment via `usePatientAssign`, and assignment cache exposure.
 * Independence: Uses Vitest, Testing Library `renderHook`/`act`/`waitFor`, and mocked auth/ingestion service modules.
 */

//#region Import

// Testing
import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, test, vi } from "vitest";

// Services & Hook Under Test
import { listClinicians } from "../../src/services/authService.js";
import {
  assignClinicianToPatient,
  createPatient,
  getRecordSeedProgress,
  listAssignmentsForPatient,
  listPatients,
  listRecords,
  seedRecords,
} from "../../src/services/ingestionService.js";
import { usePatients } from "../../src/hooks/usePatients.js";

//#endregion

//#region Fixtures

const EXISTING_PATIENTS = [
  {
    patient_id: "11111111-2222-3333-4444-555555555555",
    label: "P-001",
    dataset_source: "MIT-BIH Arrhythmia",
    source_record: "100",
    signals: ["MLII", "V5"],
    ingestion_state: "IDLE",
    registered_at: "2026-12-17T10:00:00Z",
  },
];

const CLINICIAN_ID = "99999999-8888-7777-6666-555555555555";

const EXISTING_CLINICIANS = [
  { user_id: CLINICIAN_ID, full_name: "Dr. Alice Smith" },
];

//#endregion

//#region Mocks & Setup

vi.mock("../../src/context/AuthContext.jsx", () => ({
  useAuth: () => ({ accessToken: "tok", token: "tok" }),
}));

vi.mock("../../src/services/authService.js", () => ({
  listClinicians: vi.fn(),
}));

vi.mock("../../src/services/ingestionService.js", () => ({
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
  listClinicians.mockResolvedValue([]);
  listPatients.mockResolvedValue([]);
  listAssignmentsForPatient.mockResolvedValue({ assignments: [] });
  listRecords.mockResolvedValue([]);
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

//#endregion

//#region Tests

// Groups integration tests for the usePatients hook.
describe("usePatients", () => {
  // Checks initial state, catalog records and clinicians loading, and that submitting register updates state and calls createPatient.
  test("exposes initial state, loads catalog records and clinicians, and delegates patient registration", async () => {
    const catalogRecords = [
      { record: "100", dataset_source: "MIT-BIH Arrhythmia" },
    ];
    listRecords.mockResolvedValue(catalogRecords);
    listClinicians.mockResolvedValue(EXISTING_CLINICIANS);

    const createdPayload = {
      patient_id: "pat-001",
      label: "P-004",
      record: "100",
      signals: ["MLII", "V5"],
      state: "IDLE",
    };
    createPatient.mockResolvedValue(createdPayload);

    const { result } = renderHook(() => usePatients());

    expect(result.current.patients).toEqual([]);
    expect(result.current.clinicians).toEqual([]);
    expect(result.current.loading).toBe(true);
    expect(result.current.loadError).toBe("");
    expect(result.current.selectedId).toBeNull();
    expect(result.current.selected).toBeUndefined();
    expect(result.current.assignmentsByPatient).toEqual({});
    expect(result.current.assignmentsLoadingId).toBeNull();
    expect(result.current.assignmentsErrorByPatient).toEqual({});
    expect(typeof result.current.loadPatientAssignments).toBe("function");
    expect(typeof result.current.refreshPatientAssignments).toBe("function");
    expect(result.current.catalogSeed).toBeDefined();
    expect(typeof result.current.catalogSeed.startSeed).toBe("function");
    expect(result.current.register.label).toBe("");
    expect(result.current.register.dataset).toBe("");
    expect(result.current.register.record).toBe("");
    expect(result.current.register.registering).toBe(false);
    expect(result.current.register.error).toBe("");
    expect(result.current.register.created).toBeNull();
    expect(result.current.assign.clinicianId).toBe("");
    expect(result.current.assign.assigning).toBe(false);
    expect(result.current.assign.error).toBe("");
    expect(result.current.assign.assigned).toBeNull();
    expect(result.current.assign.onUnassign).toBeUndefined();

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
      expect(result.current.records).toEqual(catalogRecords);
      expect(result.current.clinicians).toEqual(EXISTING_CLINICIANS);
      expect(result.current.catalogSeed.recordsCount).toBe(1);
    });

    expect(listPatients).toHaveBeenCalledWith("tok");
    expect(listClinicians).toHaveBeenCalledWith("tok");

    act(() => {
      result.current.register.setLabel("P-004");
      result.current.register.setDataset("mitdb");
      result.current.register.setRecord("100");
    });

    await act(async () => {
      await result.current.register.onSubmit({ preventDefault: vi.fn() });
    });

    expect(createPatient).toHaveBeenCalledWith(
      "tok",
      expect.objectContaining({
        label: "P-004",
        record: "100",
        signals: ["MLII", "V5"],
      })
    );
    expect(result.current.register.created).toEqual(createdPayload);
    expect(result.current.register.error).toBe("");
  });

  // Checks that patients load, handleSelect updates selection, and reload re-fetches patients.
  test("loads patients, supports selection via handleSelect, and reloads on demand", async () => {
    listPatients
      .mockResolvedValueOnce(EXISTING_PATIENTS)
      .mockResolvedValueOnce([]);

    const { result } = renderHook(() => usePatients());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
      expect(result.current.patients).toEqual(EXISTING_PATIENTS);
    });

    act(() => {
      result.current.handleSelect(EXISTING_PATIENTS[0]);
    });

    expect(result.current.selectedId).toBe(EXISTING_PATIENTS[0].patient_id);
    expect(result.current.selected).toEqual(EXISTING_PATIENTS[0]);

    act(() => {
      result.current.reload();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
      expect(result.current.patients).toEqual([]);
    });

    expect(listPatients).toHaveBeenCalledTimes(2);
  });

  // Checks that assign delegates assignment using the selected patient ID, reloads patients, and refreshes assignments.
  test("delegates clinician assignment for the selected patient", async () => {
    const patientId = EXISTING_PATIENTS[0].patient_id;
    const assignedPayload = {
      patient_id: patientId,
      clinician_id: CLINICIAN_ID,
      assigned_at: "2026-12-17T12:00:00Z",
    };

    listPatients.mockResolvedValue(EXISTING_PATIENTS);
    assignClinicianToPatient.mockResolvedValue(assignedPayload);

    const { result } = renderHook(() => usePatients());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
      expect(result.current.patients).toEqual(EXISTING_PATIENTS);
    });

    act(() => {
      result.current.handleSelect(EXISTING_PATIENTS[0]);
      result.current.assign.setClinicianId(CLINICIAN_ID);
    });

    await act(async () => {
      await result.current.assign.onSubmit({ preventDefault: vi.fn() });
    });

    expect(assignClinicianToPatient).toHaveBeenCalledWith(
      "tok",
      patientId,
      CLINICIAN_ID
    );
    expect(result.current.assign.assigned).toEqual(assignedPayload);
    expect(result.current.assign.clinicianId).toBe("");
    expect(listPatients).toHaveBeenCalledTimes(2);
    await waitFor(() => {
      expect(listAssignmentsForPatient).toHaveBeenCalledWith("tok", patientId);
    });
  });
});

//#endregion
