/**
 * TEST SUITE (USE PATIENTS ORCHESTRATOR HOOK)
 * Description: Integration tests for the `usePatients` hook composing patient listing, registration state, catalog records, and catalog seeding state.
 * Responsibility: Verifies initial state defaults, patient and catalog record loading, selection and reload delegation, and patient creation submission via `createPatient`.
 * Independence: Uses Vitest, Testing Library `renderHook`/`act`/`waitFor`, and mocked auth/ingestion service modules.
 */

//#region Import

// Testing
import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, test, vi } from "vitest";

// Services & Hook Under Test
import {
  createPatient,
  getRecordSeedProgress,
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

//#endregion

//#region Mocks & Setup

vi.mock("../../src/context/AuthContext.jsx", () => ({
  useAuth: () => ({ accessToken: "tok", token: "tok" }),
}));

vi.mock("../../src/services/ingestionService.js", () => ({
  createPatient: vi.fn(),
  listPatients: vi.fn(),
  listRecords: vi.fn(),
  seedRecords: vi.fn(),
  getRecordSeedProgress: vi.fn(),
}));

beforeEach(() => {
  vi.clearAllMocks();
  listPatients.mockResolvedValue([]);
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
  // Checks initial state, catalog records loading, and that submitting register updates state and calls createPatient.
  test("exposes initial state, loads catalog records, and delegates patient registration", async () => {
    const catalogRecords = [
      { record: "100", dataset_source: "MIT-BIH Arrhythmia" },
    ];
    listRecords.mockResolvedValue(catalogRecords);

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
    expect(result.current.loading).toBe(true);
    expect(result.current.loadError).toBe("");
    expect(result.current.selectedId).toBeNull();
    expect(result.current.selected).toBeUndefined();
    expect(result.current.catalogSeed).toBeDefined();
    expect(typeof result.current.catalogSeed.startSeed).toBe("function");
    expect(result.current.register.label).toBe("");
    expect(result.current.register.dataset).toBe("");
    expect(result.current.register.record).toBe("");
    expect(result.current.register.registering).toBe(false);
    expect(result.current.register.error).toBe("");
    expect(result.current.register.created).toBeNull();

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
      expect(result.current.records).toEqual(catalogRecords);
      expect(result.current.catalogSeed.recordsCount).toBe(1);
    });

    expect(listPatients).toHaveBeenCalledWith("tok");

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
});

//#endregion