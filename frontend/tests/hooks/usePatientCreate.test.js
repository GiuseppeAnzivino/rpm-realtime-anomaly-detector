/**
 * TEST SUITE (USE PATIENT CREATE HOOK)
 * Description: Unit tests for the `usePatientCreate` hook form state, validation, submission, and error handling.
 * Responsibility: Verifies missing-fields guard blocking backend/reload calls, successful patient creation with form reset, created patient state, list reload, and 409 conflict error handling.
 * Independence: Uses Vitest, Testing Library `renderHook`/`act`, and mocked ingestion service module.
 */

//#region Import

// Testing
import { act, renderHook } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";

// Service & Hook Under Test
import { createPatient } from "../../src/services/ingestionService.js";
import { usePatientCreate } from "../../src/hooks/usePatientCreate.js";

//#endregion

//#region Mocks & Setup

vi.mock("../../src/services/ingestionService.js", () => ({
  createPatient: vi.fn(),
}));

//#endregion

//#region Fixtures

const CREATED_PATIENT = {
  patient_id: "pat-001",
  label: "P-004",
  record: "mitdb/100",
  signals: ["MLII", "V5"],
  state: "IDLE",
};

//#endregion

//#region Tests

// Groups unit tests for the usePatientCreate hook.
describe("usePatientCreate", () => {
  // Checks that submitting with missing required fields sets an error and skips createPatient and reload.
  test("blocks creation when label or record is missing", async () => {
    const reload = vi.fn();
    const { result } = renderHook(() => usePatientCreate({ accessToken: "tok", reload }));

    act(() => {
      result.current.setLabel("P-004");
      result.current.setDataset("mitdb");
    });

    await act(async () => {
      await result.current.onSubmit({ preventDefault: vi.fn() });
    });

    expect(result.current.error).toBe(
      "Check the patient identifier, dataset, record, and selected signals, then try again."
    );
    expect(createPatient).not.toHaveBeenCalled();
    expect(reload).not.toHaveBeenCalled();
  });

  // Checks that valid submission creates the patient, stores created info, clears fields, and reloads.
  test("creates patient, resets form fields, stores created info and reloads", async () => {
    createPatient.mockResolvedValue(CREATED_PATIENT);
    const reload = vi.fn();
    const { result } = renderHook(() => usePatientCreate({ accessToken: "tok", reload }));

    act(() => {
      result.current.setLabel("P-004");
      result.current.setDataset("mitdb");
      result.current.setRecord("mitdb/100");
    });

    await act(async () => {
      await result.current.onSubmit({ preventDefault: vi.fn() });
    });

    expect(createPatient).toHaveBeenCalledWith("tok", {
      label: "P-004",
      record: "mitdb/100",
      signals: ["MLII", "V5"],
    });
    expect(result.current.created).toEqual(CREATED_PATIENT);
    expect(result.current.label).toBe("");
    expect(result.current.dataset).toBe("");
    expect(result.current.record).toBe("");
    expect(reload).toHaveBeenCalledTimes(1);
  });

  // Checks that a 409 conflict error from createPatient populates the duplicate-patient error state.
  test("sets error when create fails", async () => {
    createPatient.mockRejectedValue({ status: 409 });
    const { result } = renderHook(() =>
      usePatientCreate({ accessToken: "tok", reload: vi.fn() })
    );

    act(() => {
      result.current.setLabel("P-004");
      result.current.setDataset("mitdb");
      result.current.setRecord("mitdb/100");
    });

    await act(async () => {
      await result.current.onSubmit({ preventDefault: vi.fn() });
    });

    expect(result.current.error).toBe("A patient with this identifier already exists.");
  });
});

//#endregion