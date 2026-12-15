/**
 * TEST SUITE (USE CLINICIANS LIST HOOK)
 * Description: Unit tests for the `useCliniciansList` hook initial fetch, reload lifecycle, error state, and selection permission flags.
 * Responsibility: Verifies loading and clinician list population, manual reload state transitions, 500 error handling into `loadError`, and derived `selected`, `canEdit`, and `canDelete` flags for active vs. revoked clinicians.
 * Independence: Uses Vitest, Testing Library `renderHook`/`act`/`waitFor`, shared clinician test helpers, and mocked auth/service/password modules.
 */

//#region Import

// Testing
import { act, renderHook, waitFor } from "@testing-library/react";
import { expect, test, vi } from "vitest";

// Service & Hook Under Test
import { listClinicians } from "../../../src/services/authService.js";
import { useCliniciansList } from "../../../src/utils/clinicians/useCliniciansList.js";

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

// Checks that useCliniciansList loads clinicians initially, exposes accessToken, and refreshes state on reload.
test("loads clinicians and exposes accessToken and reload", async () => {
  let resolveReload;
  listClinicians
    .mockResolvedValueOnce([ADA])
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveReload = resolve;
        })
    );

  const { result } = renderHook(() => useCliniciansList());

  expect(result.current.loading).toBe(true);
  await waitFor(() => expect(result.current.loading).toBe(false));

  expect(result.current.accessToken).toBe("tok");
  expect(result.current.clinicians).toEqual([ADA]);
  expect(listClinicians).toHaveBeenCalledWith("tok");

  act(() => {
    result.current.reload();
  });
  expect(result.current.loading).toBe(true);

  await act(async () => {
    resolveReload([ADA, GRACE]);
  });

  await waitFor(() => expect(result.current.loading).toBe(false));
  expect(result.current.clinicians).toEqual([ADA, GRACE]);
});

// Checks that a 500 error from listClinicians populates loadError after loading finishes.
test("sets loadError when loading fails", async () => {
  listClinicians.mockRejectedValue({ status: 500 });
  const { result } = renderHook(() => useCliniciansList());

  await waitFor(() => expect(result.current.loading).toBe(false));
  expect(result.current.loadError).toBe("Unable to load clinicians.");
});

// Checks that changing selectedId updates selected and sets canEdit/canDelete according to clinician status.
test("computes selected, canEdit and canDelete from selectedId", async () => {
  listClinicians.mockResolvedValue([ADA, GRACE]);
  const { result } = renderHook(() => useCliniciansList());
  await waitFor(() => expect(result.current.loading).toBe(false));

  act(() => {
    result.current.setSelectedId(ADA.user_id);
  });
  await waitFor(() => expect(result.current.selected).toEqual(ADA));
  expect(result.current.canEdit).toBe(true);
  expect(result.current.canDelete).toBe(false);

  act(() => {
    result.current.setSelectedId(GRACE.user_id);
  });
  await waitFor(() => expect(result.current.selected).toEqual(GRACE));
  expect(result.current.canEdit).toBe(false);
  expect(result.current.canDelete).toBe(true);
});

//#endregion