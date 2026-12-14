import { act, renderHook, waitFor } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { listClinicians } from "../../../src/services/authService.js";
import { useCliniciansList } from "../../../src/utils/clinicians/useCliniciansList.js";
import { ADA, GRACE, setupClinicianTests } from "../../testHelpers.jsx";

vi.mock("../../../src/context/AuthContext.jsx");
vi.mock("../../../src/services/authService.js");
vi.mock("../../../src/utils/password.js");

setupClinicianTests();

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

test("sets loadError when loading fails", async () => {
  listClinicians.mockRejectedValue({ status: 500 });
  const { result } = renderHook(() => useCliniciansList());

  await waitFor(() => expect(result.current.loading).toBe(false));
  expect(result.current.loadError).toBe("Unable to load clinicians.");
});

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