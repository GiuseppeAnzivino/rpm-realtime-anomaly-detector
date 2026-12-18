/**
 * TEST SUITE (USE PATIENT ASSIGN HOOK)
 * Description: Unit tests for the `usePatientAssign` hook state, validation, assignment submission, and error handling.
 * Responsibility: Verifies missing-field guards blocking backend/callback calls, successful clinician assignment with reset and callback, and error message mapping.
 * Independence: Uses Vitest, Testing Library `renderHook`/`act`, and mocked ingestion service module.
 */

//#region Import

// Testing
import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, test, vi } from "vitest";

// Service & Hook Under Test
import { assignClinicianToPatient } from "../../src/services/ingestionService.js";
import { usePatientAssign } from "../../src/hooks/usePatientAssign.js";

//#endregion

//#region Mocks & Setup

vi.mock("../../src/services/ingestionService.js", () => ({
  assignClinicianToPatient: vi.fn(),
}));

beforeEach(() => {
  vi.clearAllMocks();
});

//#endregion

//#region Fixtures

const PATIENT_ID = "11111111-2222-3333-4444-555555555555";
const CLINICIAN_ID = "99999999-8888-7777-6666-555555555555";

const CREATED_ASSIGNMENT = {
  patient_id: PATIENT_ID,
  clinician_id: CLINICIAN_ID,
  assigned_at: "2026-12-17T12:00:00Z",
};

//#endregion

//#region Tests

// Groups unit tests for the usePatientAssign hook.
describe("usePatientAssign", () => {
  // Checks that submitting without a selected patient or clinician sets an error and skips API and callback.
  test("blocks assignment when patientId or clinicianId is missing", async () => {
    const onCompleted = vi.fn();
    const { result } = renderHook(() =>
      usePatientAssign({ accessToken: "tok", patientId: null, onCompleted })
    );

    act(() => {
      result.current.setClinicianId(CLINICIAN_ID);
    });

    await act(async () => {
      await result.current.onSubmit({ preventDefault: vi.fn() });
    });

    expect(result.current.error).toBe(
      "Select a patient and a clinician, then try again."
    );
    expect(assignClinicianToPatient).not.toHaveBeenCalled();
    expect(onCompleted).not.toHaveBeenCalled();
  });

  // Checks that valid submission assigns the clinician, stores assigned info, clears input, and calls onCompleted.
  test("assigns clinician, resets input, stores assigned info, and calls onCompleted", async () => {
    assignClinicianToPatient.mockResolvedValue(CREATED_ASSIGNMENT);
    const onCompleted = vi.fn();
    const { result } = renderHook(() =>
      usePatientAssign({ accessToken: "tok", patientId: PATIENT_ID, onCompleted })
    );

    act(() => {
      result.current.setClinicianId(CLINICIAN_ID);
    });

    await act(async () => {
      await result.current.onSubmit({ preventDefault: vi.fn() });
    });

    expect(assignClinicianToPatient).toHaveBeenCalledWith(
      "tok",
      PATIENT_ID,
      CLINICIAN_ID
    );
    expect(result.current.assigned).toEqual(CREATED_ASSIGNMENT);
    expect(result.current.clinicianId).toBe("");
    expect(result.current.error).toBe("");
    expect(onCompleted).toHaveBeenCalledTimes(1);
  });

  // Checks that a 404 error from assignClinicianToPatient sets the mapped error message.
  test("sets error when assignment fails", async () => {
    assignClinicianToPatient.mockRejectedValue({ status: 404 });
    const { result } = renderHook(() =>
      usePatientAssign({
        accessToken: "tok",
        patientId: PATIENT_ID,
        onCompleted: vi.fn(),
      })
    );

    act(() => {
      result.current.setClinicianId(CLINICIAN_ID);
    });

    await act(async () => {
      await result.current.onSubmit({ preventDefault: vi.fn() });
    });

    expect(result.current.error).toBe(
      "Record not found in the selected dataset."
    );
  });
});

//#endregion