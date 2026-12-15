/**
 * TEST SUITE (USE CLINICIAN EDIT HOOK)
 * Description: Unit tests for the `useClinicianEdit` hook form synchronization, empty-change guard, partial payload submission, and list reload.
 * Responsibility: Verifies syncing fields with a selected clinician, blocking submit when no fields changed, trimming/sending only modified fields (`fullName`, `password`), recording updated info, clearing password input, and invoking `reload`.
 * Independence: Uses Vitest, Testing Library `renderHook`/`act`, shared clinician test helpers, and mocked auth/service/password modules.
 */

//#region Import

// Testing
import { act, renderHook } from "@testing-library/react";
import { expect, test, vi } from "vitest";

// Service & Hook Under Test
import { updateClinician } from "../../../src/services/authService.js";
import { useClinicianEdit } from "../../../src/utils/clinicians/useClinicianEdit.js";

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

// Checks that syncWithClinician populates name and email, and submitting without changes sets an error and skips updateClinician.
test("syncs fields with selected clinician and rejects empty changes", async () => {
  const reload = vi.fn();
  const { result } = renderHook(() =>
    useClinicianEdit({ accessToken: "tok", selected: ADA, reload })
  );

  act(() => {
    result.current.syncWithClinician(ADA);
  });
  expect(result.current.name).toBe("Ada Lovelace");
  expect(result.current.email).toBe("ada@example.com");

  await act(async () => {
    await result.current.onSubmit({ preventDefault: vi.fn() });
  });
  expect(result.current.error).toBe("Nothing to change.");
  expect(updateClinician).not.toHaveBeenCalled();
});

// Checks that modified fields are trimmed and sent in the update payload, recording updated info, resetting password, and reloading.
test("sends only changed fields and reloads on success", async () => {
  updateClinician.mockResolvedValue(ADA);
  const reload = vi.fn();
  const { result } = renderHook(() =>
    useClinicianEdit({ accessToken: "tok", selected: ADA, reload })
  );

  act(() => {
    result.current.syncWithClinician(ADA);
    result.current.setName("  Ada King  ");
    result.current.setPassword("New-Pass-16");
  });

  await act(async () => {
    await result.current.onSubmit({ preventDefault: vi.fn() });
  });

  expect(updateClinician).toHaveBeenCalledWith("tok", ADA.user_id, {
    fullName: "Ada King",
    password: "New-Pass-16",
  });
  expect(result.current.updated).toEqual({
    email: "ada@example.com",
    password: "New-Pass-16",
  });
  expect(result.current.password).toBe("");
  expect(reload).toHaveBeenCalledTimes(1);
});

//#endregion