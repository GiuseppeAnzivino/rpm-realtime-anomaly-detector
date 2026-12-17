/**
 * TEST SUITE (ASSIGN PATIENT CARD - UNIT)
 * Description: Unit tests for AssignPatientCard rendering, selected patient state, active clinician dropdown, callbacks, and statuses.
 * Responsibility: Verifies disabled state when no patient is selected or no active clinicians are available, active-only clinician filtering and user_id/clinician_id support, controlled clinician dropdown selection, assign submit callback, absence of unassign button, and error/assigned/assigning states.
 * Independence: Renders AssignPatientCard directly with mocked prop handlers and no external service or context dependencies.
 */

//#region Import

// Testing
import { render, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";

// Component Under Test
import AssignPatientCard from "../../../src/components/patients/AssignPatientCard.jsx";

//#endregion

//#region Fixtures & Helpers

const SAMPLE_PATIENT = {
  patient_id: "11111111-2222-3333-4444-555555555555",
  label: "Patient Alpha",
};

const CLINICIAN_ID = "99999999-8888-7777-6666-555555555555";
const CLINICIAN_ID_TWO = "88888888-7777-6666-5555-444444444444";
const REVOKED_CLINICIAN_ID = "77777777-6666-5555-4444-333333333333";

const SAMPLE_CLINICIANS = [
  { user_id: CLINICIAN_ID, full_name: "Dr. Alice Smith", revoked_at: null },
  {
    clinician_id: CLINICIAN_ID_TWO,
    full_name: "Dr. Bob Jones",
    revoked_at: null,
  },
  {
    user_id: REVOKED_CLINICIAN_ID,
    full_name: "Dr. Charlie Revoked",
    revoked_at: "2026-12-01T10:00:00Z",
  },
];

function renderCard(overrideProps = {}) {
  const props = {
    selectedPatient: SAMPLE_PATIENT,
    clinicianId: "",
    setClinicianId: vi.fn(),
    assigning: false,
    error: null,
    assigned: null,
    onSubmit: vi.fn((e) => e.preventDefault()),
    clinicians: SAMPLE_CLINICIANS,
    isLoadingClinicians: false,
    ...overrideProps,
  };

  const view = render(<AssignPatientCard {...props} />);
  const card = within(
    view.getByRole("heading", { name: "Assign patient" }).closest("section")
  );
  return { ...view, card, props };
}

//#endregion

//#region Tests

// Groups unit tests for AssignPatientCard.
describe("AssignPatientCard (unit)", () => {
  // Checks that select and submit button are disabled when no patient is selected and no Unassign button is rendered.
  test("disables controls when no patient is selected and does not render Unassign", () => {
    const { card } = renderCard({
      selectedPatient: null,
      clinicianId: CLINICIAN_ID,
    });

    expect(
      card.getByText("Select a patient from the table first.")
    ).toBeInTheDocument();
    expect(card.getByLabelText("Clinician")).toBeDisabled();
    expect(card.getByRole("button", { name: "Assign" })).toBeDisabled();
    expect(card.queryByRole("button", { name: "Unassign" })).toBeNull();
  });

  // Checks that clinician dropdown includes only active clinicians, populates options, and calls setClinicianId and onSubmit.
  test("includes only active clinicians in dropdown and calls setClinicianId and onSubmit", async () => {
    const user = userEvent.setup();
    let currentClinicianId = "";

    const setClinicianId = vi.fn((nextValue) => {
      currentClinicianId = nextValue;
      rerender(renderCurrent());
    });
    const onSubmit = vi.fn((e) => e.preventDefault());

    const renderCurrent = () => (
      <AssignPatientCard
        selectedPatient={SAMPLE_PATIENT}
        clinicianId={currentClinicianId}
        setClinicianId={setClinicianId}
        assigning={false}
        error={null}
        assigned={null}
        onSubmit={onSubmit}
        clinicians={SAMPLE_CLINICIANS}
        isLoadingClinicians={false}
      />
    );

    const { card, rerender } = renderCard({
      clinicianId: currentClinicianId,
      setClinicianId,
      onSubmit,
    });

    expect(
      card.getByText("Selected patient: Patient Alpha")
    ).toBeInTheDocument();

    const clinicianSelect = card.getByLabelText("Clinician");
    const optionValues = within(clinicianSelect)
      .getAllByRole("option")
      .map((opt) => opt.value);
    expect(optionValues).toEqual(["", CLINICIAN_ID, CLINICIAN_ID_TWO]);
    expect(optionValues).not.toContain(REVOKED_CLINICIAN_ID);

    await user.selectOptions(clinicianSelect, CLINICIAN_ID);
    expect(setClinicianId).toHaveBeenCalledWith(CLINICIAN_ID);

    await user.click(card.getByRole("button", { name: "Assign" }));
    expect(onSubmit).toHaveBeenCalledTimes(1);
  });

  // Checks that select stays disabled while clinicians are loading or when no active clinicians are available.
  test("disables select while loading clinicians or when no active clinicians are available", () => {
    const { card, rerender, props } = renderCard({
      isLoadingClinicians: true,
    });

    expect(card.getByLabelText("Clinician")).toBeDisabled();
    expect(card.getByLabelText("Clinician")).toHaveTextContent(
      "Loading clinicians..."
    );

    rerender(
      <AssignPatientCard
        {...props}
        isLoadingClinicians={false}
        clinicians={[
          {
            user_id: REVOKED_CLINICIAN_ID,
            full_name: "Dr. Charlie Revoked",
            revoked_at: "2026-12-01T10:00:00Z",
          },
        ]}
      />
    );
    expect(card.getByLabelText("Clinician")).toBeDisabled();
    expect(card.getByLabelText("Clinician")).toHaveTextContent(
      "No active clinicians available"
    );
  });

  // Checks error alert rendering, assigned status, and assigning loading state.
  test("renders error alert, assigned status, and assigning loading state", () => {
    const { card, rerender, props } = renderCard({
      error: "Select a patient and a clinician, then try again.",
      assigned: {
        patient_id: SAMPLE_PATIENT.patient_id,
        clinician_id: CLINICIAN_ID,
      },
      assigning: true,
      clinicianId: CLINICIAN_ID,
    });

    expect(card.getByRole("alert")).toHaveTextContent(
      "Select a patient and a clinician, then try again."
    );
    expect(card.getByRole("status")).toHaveTextContent(CLINICIAN_ID);
    expect(card.getByRole("status")).toHaveTextContent("Patient Alpha");

    const submitBtn = card.getByRole("button", { name: "Assigning..." });
    expect(submitBtn).toBeDisabled();

    rerender(
      <AssignPatientCard {...props} assigning={false} clinicianId={CLINICIAN_ID} />
    );
    expect(card.getByRole("button", { name: "Assign" })).toBeEnabled();
  });
});

//#endregion