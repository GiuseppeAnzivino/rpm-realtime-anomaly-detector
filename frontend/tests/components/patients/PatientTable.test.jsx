/**
 * TEST SUITE (PATIENT TABLE)
 * Description: Unit tests for PatientTable rendering, loading/empty/error states, retry flow, row selection, and expandable clinician assignments.
 * Responsibility: Verifies loading indicator, patient rows and badges, empty state, error alerts, retry callback, selection callback, and assignment drawer behavior.
 * Independence: Pure presentational component tested directly with Vitest, Testing Library, and user-event.
 */

//#region Import

// Testing
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";

// Component Under Test
import PatientTable from "../../../src/components/patients/PatientTable.jsx";

//#endregion

//#region Fixtures

const PATIENT_A = {
  patient_id: "11111111-2222-3333-4444-555555555555",
  label: "Patient Alpha",
  dataset_source: "mitdb",
  source_record: "100",
  signals: ["MLII", "V5"],
  ingestion_state: "IDLE",
  registered_at: "2026-12-17T10:00:00Z",
};

const PATIENT_B = {
  patient_id: "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
  label: "Patient Beta",
  dataset_source: "mitdb",
  source_record: "101",
  signals: [],
  ingestion_state: "RUNNING",
  registered_at: "2026-12-17T11:30:00Z",
};

function renderTable(overrides = {}) {
  const props = {
    patients: [],
    loading: false,
    loadError: null,
    selectedId: null,
    onSelect: vi.fn(),
    onRetry: vi.fn(),
    ...overrides,
  };

  return {
    ...render(<PatientTable {...props} />),
    props,
  };
}

//#endregion

//#region Tests

describe("PatientTable", () => {
  // Checks that a loading message is shown while patients are being fetched.
  test("shows a loading message when loading is true", () => {
    renderTable({ loading: true, patients: [PATIENT_A] });

    expect(screen.getByText("Loading patients...")).toBeInTheDocument();
    expect(screen.queryByText("Patient Alpha")).not.toBeInTheDocument();
  });

  // Checks that an empty state message renders when there are no patients.
  test("shows a message when there are no patients", () => {
    renderTable({ patients: [] });

    expect(screen.getByText("No patients yet.")).toBeInTheDocument();
  });

  // Checks that patient rows, truncated IDs, channel counts, formatted signals, and ingestion badges render.
  test("renders patient rows with signals, channel counts, and state badges", () => {
    renderTable({ patients: [PATIENT_A, PATIENT_B] });

    expect(screen.getByText("Patient Alpha")).toBeInTheDocument();
    expect(screen.getByText("100")).toBeInTheDocument();
    expect(screen.getByText("11111111")).toBeInTheDocument();
    expect(screen.getByText("MLII, V5")).toBeInTheDocument();
    expect(screen.getByText("2")).toBeInTheDocument();
    expect(screen.getByText("idle")).toBeInTheDocument();

    expect(screen.getByText("Patient Beta")).toBeInTheDocument();
    expect(screen.getByText("101")).toBeInTheDocument();
    expect(screen.getByText("aaaaaaaa")).toBeInTheDocument();
    expect(screen.getByText("0")).toBeInTheDocument();
    expect(screen.getByText("running")).toBeInTheDocument();
    expect(screen.getAllByText("—").length).toBeGreaterThanOrEqual(1);
  });

  // Checks that an error alert and Retry button render when loadError is provided.
  test("shows an error alert and triggers onRetry when Retry is clicked", async () => {
    const user = userEvent.setup();
    const onRetry = vi.fn();
    renderTable({
      loadError: "Unable to load patients.",
      onRetry,
    });

    expect(screen.getByRole("alert")).toHaveTextContent("Unable to load patients.");

    await user.click(screen.getByRole("button", { name: "Retry" }));

    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  // Checks that clicking a row invokes onSelect with that patient and highlights the selected row.
  test("calls onSelect and marks the selected row", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    const { rerender } = render(
      <PatientTable
        patients={[PATIENT_A, PATIENT_B]}
        loading={false}
        loadError={null}
        selectedId={null}
        onSelect={onSelect}
        onRetry={vi.fn()}
      />
    );

    const row = screen.getByText("Patient Alpha").closest("tr");
    expect(row).not.toHaveClass("selected");

    await user.click(row);
    expect(onSelect).toHaveBeenCalledTimes(1);
    expect(onSelect).toHaveBeenCalledWith(PATIENT_A);

    rerender(
      <PatientTable
        patients={[PATIENT_A, PATIENT_B]}
        loading={false}
        loadError={null}
        selectedId={PATIENT_A.patient_id}
        onSelect={onSelect}
        onRetry={vi.fn()}
      />
    );

    expect(screen.getByText("Patient Alpha").closest("tr")).toHaveClass("selected");
    expect(screen.getByText("Patient Beta").closest("tr")).not.toHaveClass("selected");
  });

  // Checks assignment toggle label, drawer expansion, cached clinicians, and click propagation isolation.
  test("expands clinician assignments without triggering row selection", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    const onToggleAssignments = vi.fn();

    renderTable({
      patients: [PATIENT_A],
      onSelect,
      onToggleAssignments,
      assignmentsByPatient: {
        [PATIENT_A.patient_id]: [
          {
            id: "clin-1",
            label: "Dr. Alice Smith",
            assignedAt: "2026-12-18T09:00:00Z",
          },
        ],
      },
    });

    const toggleButton = screen.getByRole("button", { name: "Clinicians (1)" });
    expect(toggleButton).toHaveAttribute("aria-expanded", "false");

    await user.click(toggleButton);

    expect(onToggleAssignments).toHaveBeenCalledTimes(1);
    expect(onToggleAssignments).toHaveBeenCalledWith(PATIENT_A.patient_id);
    expect(onSelect).not.toHaveBeenCalled();

    const hideButton = screen.getByRole("button", { name: "Hide" });
    expect(hideButton).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Dr. Alice Smith")).toBeInTheDocument();

    await user.click(hideButton);
    expect(screen.queryByText("Dr. Alice Smith")).not.toBeInTheDocument();
  });

  // Checks loading and error states rendered inside the expanded assignment drawer.
  test("renders loading and error states inside the assignment drawer", async () => {
    const user = userEvent.setup();
    const { rerender } = renderTable({
      patients: [PATIENT_A],
      assignmentsLoadingId: PATIENT_A.patient_id,
    });

    await user.click(screen.getByRole("button", { name: "Clinicians" }));
    expect(screen.getByText("Loading assigned clinicians...")).toBeInTheDocument();

    rerender(
      <PatientTable
        patients={[PATIENT_A]}
        loading={false}
        loadError={null}
        selectedId={null}
        onSelect={vi.fn()}
        onRetry={vi.fn()}
        assignmentsLoadingId={null}
        assignmentsErrorByPatient={{
          [PATIENT_A.patient_id]: "Unable to load assigned clinicians.",
        }}
      />
    );

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Unable to load assigned clinicians."
    );
  });
});

//#endregion
