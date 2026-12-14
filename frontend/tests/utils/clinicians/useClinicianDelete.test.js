import { act, renderHook } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { deleteClinician } from "../../../src/services/authService.js";
import { useClinicianDelete } from "../../../src/utils/clinicians/useClinicianDelete.js";
import { GRACE, setupClinicianTests } from "../../testHelpers.jsx";

vi.mock("../../../src/context/AuthContext.jsx");
vi.mock("../../../src/services/authService.js");
vi.mock("../../../src/utils/password.js");

setupClinicianTests();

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