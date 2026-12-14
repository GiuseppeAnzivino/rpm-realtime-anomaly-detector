import { act, renderHook } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { createClinician } from "../../../src/services/authService.js";
import { useClinicianCreate } from "../../../src/utils/clinicians/useClinicianCreate.js";
import { ADA, setupClinicianTests } from "../../testHelpers.jsx";

vi.mock("../../../src/context/AuthContext.jsx");
vi.mock("../../../src/services/authService.js");
vi.mock("../../../src/utils/password.js");

setupClinicianTests();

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