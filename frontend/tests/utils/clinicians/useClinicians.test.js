import { act, renderHook, waitFor } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import {
  createClinician,
  deleteClinician,
  listClinicians,
  revokeClinician,
  updateClinician,
} from "../../../src/services/authService.js";
import { useClinicians } from "../../../src/utils/clinicians/useClinicians.js";
import { ADA, GRACE, setupClinicianTests } from "../../testHelpers.jsx";

vi.mock("../../../src/context/AuthContext.jsx");
vi.mock("../../../src/services/authService.js");
vi.mock("../../../src/utils/password.js");

setupClinicianTests();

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