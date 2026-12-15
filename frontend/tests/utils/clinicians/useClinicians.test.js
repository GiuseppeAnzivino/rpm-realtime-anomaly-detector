/**
 * TEST SUITE (USE CLINICIANS ORCHESTRATOR HOOK)
 * Description: Integration tests for the `useClinicians` hook composing list, create, edit, revoke, and delete state and selection resets.
 * Responsibility: Verifies initial clinician list loading, row selection syncing edit state, partial edit submission, confirmation reset and edit sync when switching rows, and selection/edit state clearing after delete confirmation.
 * Independence: Uses Vitest, Testing Library `renderHook`/`act`/`waitFor`, shared clinician test helpers, and mocked auth/service/password modules.
 */

//#region Import

// Testing
import { act, renderHook, waitFor } from "@testing-library/react";
import { expect, test, vi } from "vitest";

// Services & Hook Under Test
import {
  createClinician,
  deleteClinician,
  listClinicians,
  revokeClinician,
  updateClinician,
} from "../../../src/services/authService.js";
import { useClinicians } from "../../../src/utils/clinicians/useClinicians.js";

// Test Helpers
import { ADA, GRACE, setupClinicianTests } from "../../testHelpers.jsx";

//#endregion

//#region Mocks & Setup

vi.mock("../../../src/context/AuthContext.jsx");
vi.mock("../../../src/services/authService.js");
vi.mock("../../../src/utils/password.js");

setupClinicianTests();

//#endregion

//#region Tests

// Checks that useClinicians loads clinicians, coordinates edit/revoke/delete flows, and resets selection state appropriately.
test("composes list, create, edit, revoke and delete hooks and resets state on selection", async () => {
  listClinicians.mockResolvedValue([ADA, GRACE]);
  createClinician.mockResolvedValue(ADA);
  updateClinician.mockResolvedValue(ADA);
  revokeClinician.mockResolvedValue(null);
  deleteClinician.mockResolvedValue(null);

  const { result } = renderHook(() => useClinicians());
  await waitFor(() => expect(result.current.loading).toBe(false));

  act(() => {
    result.current.handleSelect(ADA);
  });
  expect(result.current.selectedId).toBe(ADA.user_id);
  expect(result.current.edit.name).toBe("Ada Lovelace");

  act(() => {
    result.current.edit.setName("Ada Byron");
  });
  await act(async () => {
    await result.current.edit.onSubmit({ preventDefault: vi.fn() });
  });
  expect(updateClinician).toHaveBeenCalledWith("tok", ADA.user_id, {
    fullName: "Ada Byron",
  });

  act(() => {
    result.current.revoke.onAskConfirm({ preventDefault: vi.fn() });
    result.current.handleSelect(GRACE);
  });
  expect(result.current.revoke.confirm).toBe(false);
  expect(result.current.edit.name).toBe("Grace Hopper");

  act(() => {
    result.current.remove.onAskConfirm({ preventDefault: vi.fn() });
  });
  await act(async () => {
    await result.current.remove.onConfirm();
  });
  expect(deleteClinician).toHaveBeenCalledWith("tok", GRACE.user_id);
  expect(result.current.selectedId).toBeNull();
  expect(result.current.edit.name).toBe("");
});

//#endregion