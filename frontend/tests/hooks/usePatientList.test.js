/**
 * TEST SUITE (USE PATIENTS LIST HOOK)
 * Description: Unit tests for the `usePatientsList` hook initial fetch, reload lifecycle, error state, and patient selection.
 * Responsibility: Verifies loading and patient list population, manual reload state transitions, error handling into `loadError`, and derived `selected` patient from `selectedId`.
 * Independence: Uses Vitest, Testing Library `renderHook`/`act`/`waitFor`, and mocked auth/ingestion service modules.
 */

//#region Import

// Testing
import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";

// Service & Hook Under Test
import { listPatients } from "../../src/services/ingestionService.js";
import { usePatientsList } from "../../src/hooks/usePatientList.js";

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

//#endregion

//#region Mocks & Setup

vi.mock("../../src/context/AuthContext.jsx", () => ({
  useAuth: () => ({ accessToken: "tok", token: "tok" }),
}));

vi.mock("../../src/services/ingestionService.js", () => ({
  listPatients: vi.fn(),
}));

beforeEach(() => {
  vi.clearAllMocks();
});

//#endregion

//#region Tests

// Checks that usePatientsList loads patients initially, exposes accessToken, and refreshes state on reload.
test("loads patients and exposes accessToken and reload", async () => {
  let resolveReload;
  listPatients
    .mockResolvedValueOnce([PATIENT_A])
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveReload = resolve;
        })
    );

  const { result } = renderHook(() => usePatientsList());

  expect(result.current.loading).toBe(true);
  await waitFor(() => expect(result.current.loading).toBe(false));

  expect(result.current.accessToken).toBe("tok");
  expect(result.current.patients).toEqual([PATIENT_A]);
  expect(listPatients).toHaveBeenCalledWith("tok");

  act(() => {
    result.current.reload();
  });
  expect(result.current.loading).toBe(true);
  expect(result.current.loadError).toBe("");

  await act(async () => {
    resolveReload([PATIENT_A, PATIENT_B]);
  });

  await waitFor(() => expect(result.current.loading).toBe(false));
  expect(result.current.patients).toEqual([PATIENT_A, PATIENT_B]);
});

// Checks that an error from listPatients populates loadError after loading finishes.
test("sets loadError when loading fails", async () => {
  listPatients.mockRejectedValue({ status: 500 });
  const { result } = renderHook(() => usePatientsList());

  await waitFor(() => expect(result.current.loading).toBe(false));
  expect(result.current.loadError).toBe("Unable to load patients.");
});

// Checks that changing selectedId updates selected to the matching patient or undefined when cleared.
test("computes selected from selectedId", async () => {
  listPatients.mockResolvedValue([PATIENT_A, PATIENT_B]);
  const { result } = renderHook(() => usePatientsList());
  await waitFor(() => expect(result.current.loading).toBe(false));

  expect(result.current.selected).toBeUndefined();

  act(() => {
    result.current.setSelectedId(PATIENT_A.patient_id);
  });
  await waitFor(() => expect(result.current.selected).toEqual(PATIENT_A));

  act(() => {
    result.current.setSelectedId(PATIENT_B.patient_id);
  });
  await waitFor(() => expect(result.current.selected).toEqual(PATIENT_B));
});

//#endregion