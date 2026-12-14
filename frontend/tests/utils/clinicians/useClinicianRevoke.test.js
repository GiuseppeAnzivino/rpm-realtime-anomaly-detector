import { act, renderHook } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { revokeClinician } from "../../../src/services/authService.js";
import { useClinicianRevoke } from "../../../src/utils/clinicians/useClinicianRevoke.js";
import { ADA, setupClinicianTests } from "../../testHelpers.jsx";

vi.mock("../../../src/context/AuthContext.jsx");
vi.mock("../../../src/services/authService.js");
vi.mock("../../../src/utils/password.js");

setupClinicianTests();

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