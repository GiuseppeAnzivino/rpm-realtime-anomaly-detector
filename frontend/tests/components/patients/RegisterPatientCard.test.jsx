/**
- TEST SUITE (REGISTER PATIENT CARD)
- Description: Integration tests for registering patients, dataset/record selection, error alerts, and loading states.
- Responsibility: Verifies successful patient registration with status feedback and form reset, error mapping across HTTP/network statuses while keeping form values, and submit button disabling during requests.
- Independence: Uses Vitest, Testing Library, `user-event`, and mocked auth/ingestion service modules.
 */

//#region Import

// Testing
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";

// Component & Services Under Test
import PatientSimulation from "../../../src/components/patients/PatientSimulation.jsx";
import { createPatient } from "../../../src/services/ingestionService.js";

//#endregion

//#region Mocks & Setup

vi.mock("../../../src/context/AuthContext.jsx", () => ({
  useAuth: () => ({ accessToken: "tok", token: "tok" }),
}));

vi.mock("../../../src/services/ingestionService.js", () => ({
  createPatient: vi.fn(),
}));

beforeEach(() => {
  vi.clearAllMocks();
});

//#endregion

//#region Helpers & Fixtures

const CREATED_PATIENT = {
  patient_id: "pat-001",
  label: "P-004",
  record: "mitdb/100",
  signals: ["MLII", "V5"],
  state: "IDLE",
};

function registerCard() {
  const heading = screen.getByRole("heading", { name: "Register patient" });
  return within(heading.closest("section"));
}

async function fillRegisterForm(user, { label = "P-004", dataset = "mitdb", record = "mitdb/100" } = {}) {
  const card = registerCard();
  if (label !== "") {
    await user.type(card.getByLabelText("Patient identifier"), label);
  }
  if (dataset !== "") {
    await user.selectOptions(card.getByLabelText("Dataset"), dataset);
  }
  if (record !== "") {
    await user.selectOptions(card.getByLabelText("Record"), record);
  }
  return card;
}

//#endregion

//#region Tests

describe("RegisterPatientCard", () => {
  // Checks that submitting valid data registers the patient, shows status feedback, and resets inputs.
  test("registers a patient, shows status feedback, and resets the form", async () => {
    const user = userEvent.setup();
    createPatient.mockResolvedValue(CREATED_PATIENT);

    render(<PatientSimulation />);
    const card = await fillRegisterForm(user);

    await user.click(card.getByRole("button", { name: "Register" }));

    expect(createPatient).toHaveBeenCalledWith(
      "tok",
      expect.objectContaining({
        label: "P-004",
        record: "mitdb/100",
        signals: ["MLII", "V5"],
      })
    );
    expect(await card.findByRole("status")).toHaveTextContent("P-004");
    expect(card.getByRole("status")).toHaveTextContent("IDLE");
    expect(card.getByLabelText("Patient identifier")).toHaveValue("");
    expect(card.getByLabelText("Dataset")).toHaveValue("");
    expect(card.getByLabelText("Record")).toHaveValue("");
  });

  // Checks error alerts across 409, 404, 401, 403, 422, 503, and network (0) statuses while preserving form values.
  test.each([
    [409, "already exists"],
    [404, "Record not found"],
    [401, "Your session has expired"],
    [403, "do not have permission to register"],
    [422, "Check the patient identifier"],
    [503, "Unable to read the record file"],
    [0, "Unable to reach the server"],
  ])("shows a register error for status %i and keeps the form", async (status, text) => {
    const user = userEvent.setup();
    createPatient.mockRejectedValue({ status });

    render(<PatientSimulation />);
    const card = await fillRegisterForm(user);

    await user.click(card.getByRole("button", { name: "Register" }));

    expect(await card.findByRole("alert")).toHaveTextContent(text);
    expect(card.getByLabelText("Patient identifier")).toHaveValue("P-004");
    expect(card.getByLabelText("Dataset")).toHaveValue("mitdb");
    expect(card.getByLabelText("Record")).toHaveValue("mitdb/100");
    expect(card.getByRole("button", { name: "Register" })).toBeEnabled();
  });

  // Checks that the submit button shows "Registering..." and is disabled while createPatient is pending.
  test("disables the register button while the request is in progress", async () => {
    const user = userEvent.setup();
    let finish;
    createPatient.mockReturnValue(
      new Promise((resolve) => {
        finish = resolve;
      })
    );

    render(<PatientSimulation />);
    const card = await fillRegisterForm(user);

    await user.click(card.getByRole("button", { name: "Register" }));

    expect(card.getByRole("button", { name: "Registering..." })).toBeDisabled();
    finish(CREATED_PATIENT);
    expect(await card.findByRole("button", { name: "Register" })).toBeEnabled();
  });
});

//#endregion