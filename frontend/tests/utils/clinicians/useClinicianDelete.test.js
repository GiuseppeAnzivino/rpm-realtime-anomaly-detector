/**
 * TEST SUITE (USE CLINICIAN DELETE HOOK)
 * Description: Unit tests for the `useClinicianDelete` hook confirmation prompt, deletion flow, callbacks, and list reload.
 * Responsibility: Verifies confirmation state toggling, `deleteClinician` invocation with access token and target ID, `deletedName` state update, and `onAfterDelete` plus `reload` callbacks.
 * Independence: Uses Vitest, Testing Library `renderHook`/`act`, shared clinician test helpers, and mocked auth/service/password modules.
 */

//#region Import

// Testing
import { act, renderHook } from "@testing-library/react";
import { expect, test, vi } from "vitest";

// Service & Hook Under Test
import { deleteClinician } from "../../../src/services/authService.js";
import { useClinicianDelete } from "../../../src/utils/clinicians/useClinicianDelete.js";

// Test Helpers
import { GRACE, setupClinicianTests } from "../../testHelpers.jsx";

//#endregion

//#region Mocks & Setup

vi.mock("../../../src/context/AuthContext.jsx");
vi.mock("../../../src/services/authService.js");
vi.mock("../../../src/utils/password.js");

setupClinicianTests();

//#endregion

//#region Tests

// Checks that onAskConfirm sets confirm state and onConfirm deletes the clinician, records deletedName, and triggers callbacks.
test("asks confirmation, deletes clinician, runs onAfterDelete and reloads", async () => {
  deleteClinician.mockResolvedValue(null);
  const reload = vi.fn();
  const onAfterDelete = vi.fn();
  const { result } = renderHook(() =>
    useClinicianDelete({ accessToken: "tok", selected: GRACE, reload, onAfterDelete })
  );

  act(() => {
    result.current.onAskConfirm({ preventDefault: vi.fn() });
  });
  expect(result.current.confirm).toBe(true);

  await act(async () => {
    await result.current.onConfirm();
  });

  expect(deleteClinician).toHaveBeenCalledWith("tok", GRACE.user_id);
  expect(result.current.deletedName).toBe("Grace Hopper");
  expect(onAfterDelete).toHaveBeenCalledTimes(1);
  expect(reload).toHaveBeenCalledTimes(1);
});

//#endregion