/**
 * TEST SUITE (USE CLINICIAN REVOKE HOOK)
 * Description: Unit tests for the `useClinicianRevoke` hook confirmation prompt, revocation flow, list reload, and feedback reset.
 * Responsibility: Verifies confirmation toggling, `revokeClinician` invocation with access token and target ID, `revokedName` and `confirm` state updates, `reload` invocation, and `resetFeedback` clearing state.
 * Independence: Uses Vitest, Testing Library `renderHook`/`act`, shared clinician test helpers, and mocked auth/service/password modules.
 */

//#region Import

// Testing
import { act, renderHook } from "@testing-library/react";
import { expect, test, vi } from "vitest";

// Service & Hook Under Test
import { revokeClinician } from "../../../src/services/authService.js";
import { useClinicianRevoke } from "../../../src/utils/clinicians/useClinicianRevoke.js";

// Test Helpers
import { ADA, setupClinicianTests } from "../../testHelpers.jsx";

//#endregion

//#region Mocks & Setup

vi.mock("../../../src/context/AuthContext.jsx");
vi.mock("../../../src/services/authService.js");
vi.mock("../../../src/utils/password.js");

setupClinicianTests();

//#endregion

//#region Tests

// Checks that onAskConfirm sets confirm state, onConfirm revokes the clinician and reloads, and resetFeedback clears revokedName.
test("asks confirmation, revokes clinician, reloads and resets feedback", async () => {
  revokeClinician.mockResolvedValue(null);
  const reload = vi.fn();
  const { result } = renderHook(() =>
    useClinicianRevoke({ accessToken: "tok", selected: ADA, reload })
  );

  act(() => {
    result.current.onAskConfirm({ preventDefault: vi.fn() });
  });
  expect(result.current.confirm).toBe(true);

  await act(async () => {
    await result.current.onConfirm();
  });

  expect(revokeClinician).toHaveBeenCalledWith("tok", ADA.user_id);
  expect(result.current.revokedName).toBe("Ada Lovelace");
  expect(result.current.confirm).toBe(false);
  expect(reload).toHaveBeenCalledTimes(1);

  act(() => {
    result.current.resetFeedback();
  });
  expect(result.current.revokedName).toBe("");
});

//#endregion