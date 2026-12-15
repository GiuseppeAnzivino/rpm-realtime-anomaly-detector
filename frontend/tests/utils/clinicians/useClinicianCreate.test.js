/**
 * TEST SUITE (USE CLINICIAN CREATE HOOK)
 * Description: Unit tests for the `useClinicianCreate` hook form state, validation, submission, and error handling.
 * Responsibility: Verifies missing-password guard blocking backend/reload calls, successful clinician creation with form reset, created credentials state, list reload, and 409 conflict error handling.
 * Independence: Uses Vitest, Testing Library `renderHook`/`act`, shared clinician test helpers, and mocked auth/service/password modules.
 */

//#region Import

// Testing
import { act, renderHook } from "@testing-library/react";
import { expect, test, vi } from "vitest";

// Service & Hook Under Test
import { createClinician } from "../../../src/services/authService.js";
import { useClinicianCreate } from "../../../src/utils/clinicians/useClinicianCreate.js";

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

// Checks that submitting without a generated password sets an error and skips createClinician and reload.
test("blocks creation when password is missing", async () => {
  const reload = vi.fn();
  const { result } = renderHook(() => useClinicianCreate({ accessToken: "tok", reload }));

  act(() => {
    result.current.setName("Alan Turing");
    result.current.setEmail("alan@example.com");
  });

  await act(async () => {
    await result.current.onSubmit({ preventDefault: vi.fn() });
  });

  expect(result.current.error).toBe("Generate a password first.");
  expect(createClinician).not.toHaveBeenCalled();
  expect(reload).not.toHaveBeenCalled();
});

// Checks that valid submission creates the clinician, records created credentials, clears fields, and reloads.
test("creates clinician, resets form fields, stores created info and reloads", async () => {
  createClinician.mockResolvedValue(ADA);
  const reload = vi.fn();
  const { result } = renderHook(() => useClinicianCreate({ accessToken: "tok", reload }));

  act(() => {
    result.current.setName("Alan Turing");
    result.current.setEmail("alan@example.com");
    result.current.setPassword("Generated-Pass-16");
  });

  await act(async () => {
    await result.current.onSubmit({ preventDefault: vi.fn() });
  });

  expect(createClinician).toHaveBeenCalledWith("tok", {
    email: "alan@example.com",
    fullName: "Alan Turing",
    password: "Generated-Pass-16",
  });
  expect(result.current.created).toEqual({
    email: "alan@example.com",
    password: "Generated-Pass-16",
  });
  expect(result.current.name).toBe("");
  expect(result.current.email).toBe("");
  expect(result.current.password).toBe("");
  expect(reload).toHaveBeenCalledTimes(1);
});

// Checks that a 409 conflict error from createClinician populates the duplicate-email error state.
test("sets error when create fails", async () => {
  createClinician.mockRejectedValue({ status: 409 });
  const { result } = renderHook(() => useClinicianCreate({ accessToken: "tok", reload: vi.fn() }));

  act(() => {
    result.current.setName("Alan Turing");
    result.current.setEmail("alan@example.com");
    result.current.setPassword("Generated-Pass-16");
  });

  await act(async () => {
    await result.current.onSubmit({ preventDefault: vi.fn() });
  });

  expect(result.current.error).toBe("A user with this email already exists.");
});

//#endregion