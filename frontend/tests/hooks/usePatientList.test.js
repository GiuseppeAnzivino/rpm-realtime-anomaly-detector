/**
 * TEST SUITE (USE PATIENTS LIST HOOK)
 * Description: Unit tests for the `usePatientsList` hook initial fetch, reload lifecycle, error state, patient selection, and assignment caching.
 * Responsibility: Verifies loading and patient list population, prefetching and caching of clinician assignments, manual reload state transitions, error handling into `loadError`, and derived `selected` patient from `selectedId`.
 * Independence: Uses Vitest, Testing Library `renderHook`/`act`/`waitFor`, and mocked auth/ingestion service modules.
 */

//#region Import

// Testing
import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";

// Service & Hook Under Test
import {
  listAssignmentsForPatient,
  listPatients,
} from "../../src/services/ingestionService.js";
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

const CLINICIAN_ID = "99999999-8888-7777-6666-555555555555";

const CLINICIANS = [
  {
    user_id: CLINICIAN_ID,
    first_name: "Alice",
    last_name: "Smith",
  },
];

//#endregion

//#region Mocks & Setup

vi.mock("../../src/context/AuthContext.jsx", () => ({
  useAuth: () => ({ accessToken: "tok", token: "tok" }),
}));

vi.mock("../../src/services/ingestionService.js", () => ({
  listPatients: vi.fn(),
  listAssignmentsForPatient: vi.fn(),
}));

beforeEach(() => {
  vi.clearAllMocks();
  listPatients.mockResolvedValue([]);
  listAssignmentsForPatient.mockResolvedValue({ assignments: [] });
});

//#endregion

//#region Tests

// Checks that usePatientsList loads patients initially, prefetches assignments, exposes accessToken, and refreshes state on reload.
test("loads patients, prefetches assignments, and exposes accessToken and reload", async () => {
  let resolveReload;
  listPatients
    .mockResolvedValueOnce([PATIENT_A])
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveReload = resolve;
        })
    );

  listAssignmentsForPatient.mockResolvedValueOnce({
    assignments: [
      {
        patient_id: PATIENT_A.patient_id,
        clinician_id: CLINICIAN_ID,
        assigned_at: "2026-12-18T09:00:00Z",
      },
    ],
  });

  const { result } = renderHook(() =>
    usePatientsList({ clinicians: CLINICIANS })
  );

  expect(result.current.loading).toBe(true);
  await waitFor(() => expect(result.current.loading).toBe(false));

  expect(result.current.accessToken).toBe("tok");
  expect(result.current.patients).toEqual([PATIENT_A]);
  expect(listPatients).toHaveBeenCalledWith("tok");

  await waitFor(() =>
    expect(result.current.assignmentsByPatient[PATIENT_A.patient_id]).toEqual([
      {
        id: CLINICIAN_ID,
        clinicianId: CLINICIAN_ID,
        patientId: PATIENT_A.patient_id,
        assignedAt: "2026-12-18T09:00:00Z",
        label: "Alice Smith",
      },
    ])
  );

  act(() => {
    result.current.reload();
  });
  expect(result.current.loading).toBe(true);
  expect(result.current.loadError).toBe("");
  expect(result.current.assignmentsByPatient).toEqual({});

  await waitFor(() => expect(listPatients).toHaveBeenCalledTimes(2));

  await act(async () => {
    resolveReload([PATIENT_A, PATIENT_B]);
  });

  await waitFor(() => expect(result.current.loading).toBe(false));
  expect(result.current.patients).toEqual([PATIENT_A, PATIENT_B]);
});

// Checks that an error from listPatients populates loadError after loading finishes.
test("sets loadError when loading fails", async () => {
  listPatients.mockRejectedValueOnce({ status: 500 });
  const { result } = renderHook(() => usePatientsList());

  await waitFor(() => expect(result.current.loading).toBe(false));
  expect(result.current.loadError).toBe("Unable to load patients.");
  expect(listAssignmentsForPatient).not.toHaveBeenCalled();
});

// Checks that changing selectedId updates selected to the matching patient or undefined when cleared.
test("computes selected from selectedId", async () => {
  listPatients.mockResolvedValueOnce([PATIENT_A, PATIENT_B]);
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

// Checks cache reuse, forced refresh, and error recording for loadPatientAssignments.
test("supports cached loadPatientAssignments, refreshPatientAssignments, and error handling", async () => {
  listPatients.mockResolvedValueOnce([PATIENT_A]);
  listAssignmentsForPatient
    .mockResolvedValueOnce({ assignments: [] })
    .mockResolvedValueOnce({
      assignments: [
        {
          patient_id: PATIENT_A.patient_id,
          clinician_id: CLINICIAN_ID,
          clinician_name: "Dr. Alice Smith",
          assigned_at: "2026-12-18T10:00:00Z",
        },
      ],
    })
    .mockRejectedValueOnce({ status: 403 });

  const { result } = renderHook(() => usePatientsList());
  await waitFor(() => expect(result.current.loading).toBe(false));
  await waitFor(() =>
    expect(result.current.assignmentsByPatient[PATIENT_A.patient_id]).toEqual([])
  );

  // Cached: should not trigger another network call.
  await act(async () => {
    await result.current.loadPatientAssignments(PATIENT_A.patient_id);
  });
  expect(listAssignmentsForPatient).toHaveBeenCalledTimes(1);

  // Forced refresh: updates cached assignments.
  await act(async () => {
    await result.current.refreshPatientAssignments(PATIENT_A.patient_id);
  });
  expect(listAssignmentsForPatient).toHaveBeenCalledTimes(2);
  expect(result.current.assignmentsByPatient[PATIENT_A.patient_id]).toEqual([
    {
      id: CLINICIAN_ID,
      clinicianId: CLINICIAN_ID,
      patientId: PATIENT_A.patient_id,
      assignedAt: "2026-12-18T10:00:00Z",
      label: "Dr. Alice Smith",
    },
  ]);

  // Error on forced refresh: populates assignmentsErrorByPatient without clearing previous cache.
  await act(async () => {
    await result.current.refreshPatientAssignments(PATIENT_A.patient_id);
  });
  expect(result.current.assignmentsErrorByPatient[PATIENT_A.patient_id]).toBe(
    "You do not have permission to view assignments."
  );
  expect(result.current.assignmentsByPatient[PATIENT_A.patient_id]).toHaveLength(1);
});

//#endregion
