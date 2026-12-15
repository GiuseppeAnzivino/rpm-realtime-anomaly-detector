/**
- TEST SUITE (USE PATIENTS ORCHESTRATOR HOOK)
- Description: Integration tests for the `usePatients` hook composing patient registration state and placeholder list/selection state.
- Responsibility: Verifies initial state defaults and delegation of patient creation form updates and submission to `createPatient`.
- Independence: Uses Vitest, Testing Library `renderHook`/`act`, and mocked auth/ingestion service modules.
 */

//#region Import

// Testing
import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, test, vi } from "vitest";

// Services & Hook Under Test
import { createPatient } from "../../src/services/ingestionService.js";
import { usePatients } from "../../src/hooks/usePatients.js";

//#endregion

//#region Mocks & Setup

vi.mock("../../src/context/AuthContext.jsx", () => ({
  useAuth: () => ({ accessToken: "tok", token: "tok" }),
}));

vi.mock("../../src/services/ingestionService.js", () => ({
  createPatient: vi.fn(),
}));

beforeEach(() => {
  vi.clearAllMocks();
});

//#endregion

//#region Tests

// Groups integration tests for the usePatients hook.
describe("usePatients", () => {
  // Checks initial state and that submitting register updates state and calls createPatient.
  test("exposes initial state and delegates patient registration", async () => {
    const createdPayload = {
      patient_id: "pat-001",
      label: "P-004",
      record: "mitdb/100",
      signals: ["MLII", "V5"],
      state: "IDLE",
    };
    createPatient.mockResolvedValue(createdPayload);

    const { result } = renderHook(() => usePatients());

    expect(result.current.patients).toEqual([]);
    expect(result.current.loading).toBe(false);
    expect(result.current.loadError).toBeNull();
    expect(result.current.selectedId).toBeNull();
    expect(result.current.selected).toBeNull();
    expect(result.current.register.label).toBe("");
    expect(result.current.register.dataset).toBe("");
    expect(result.current.register.record).toBe("");
    expect(result.current.register.registering).toBe(false);
    expect(result.current.register.error).toBe("");
    expect(result.current.register.created).toBeNull();

    act(() => {
      result.current.register.setLabel("P-004");
      result.current.register.setDataset("mitdb");
      result.current.register.setRecord("mitdb/100");
    });

    await act(async () => {
      await result.current.register.onSubmit({ preventDefault: vi.fn() });
    });

    expect(createPatient).toHaveBeenCalledWith(
      "tok",
      expect.objectContaining({
        label: "P-004",
        record: "mitdb/100",
        signals: ["MLII", "V5"],
      })
    );
    expect(result.current.register.created).toEqual(createdPayload);
    expect(result.current.register.error).toBe("");
  });
});

//#endregion