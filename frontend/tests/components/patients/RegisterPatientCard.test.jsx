/**
 * TEST SUITE (REGISTER PATIENT CARD - UNIT)
 * Description: Unit tests for RegisterPatientCard rendering, dynamic dataset/record dropdowns, callbacks, and states.
 * Responsibility: Verifies dynamic options from records, dataset change resetting record, loading/error/created states, and form submit/disable behavior.
 * Independence: Renders RegisterPatientCard directly with mocked prop handlers and no external service or context dependencies.
 */

//#region Import

// Testing
import { render, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";

// Component Under Test
import RegisterPatientCard from "../../../src/components/patients/RegisterPatientCard.jsx";

//#endregion

//#region Fixtures & Helpers

const SAMPLE_RECORDS = [
  { record: "100", dataset_source: "mitdb" },
  { record: "101", dataset_source: "mitdb" },
  { record: "bidmc01", dataset_source: "bidmc" },
];

function renderCard(overrideProps = {}) {
  const props = {
    label: "",
    setLabel: vi.fn(),
    dataset: "",
    setDataset: vi.fn(),
    record: "",
    setRecord: vi.fn(),
    registering: false,
    error: null,
    created: null,
    onSubmit: vi.fn((e) => e.preventDefault()),
    records: SAMPLE_RECORDS,
    isLoadingRecords: false,
    ...overrideProps,
  };

  const view = render(<RegisterPatientCard {...props} />);
  const card = within(view.getByRole("heading", { name: "Register patient" }).closest("section"));
  return { ...view, card, props };
}

//#endregion

//#region Tests

// Groups unit tests for RegisterPatientCard.
describe("RegisterPatientCard (unit)", () => {
  // Checks that unique datasets are derived from records and records are filtered by dataset.
  test("populates unique datasets from records and filters records by selected dataset", () => {
    const { card, rerender, props } = renderCard({ dataset: "" });

    const datasetSelect = card.getByLabelText("Dataset");
    const datasetOptions = within(datasetSelect)
      .getAllByRole("option")
      .map((opt) => opt.value);

    expect(datasetOptions).toEqual(["", "mitdb", "bidmc"]);
    expect(card.getByLabelText("Record")).toBeDisabled();

    rerender(<RegisterPatientCard {...props} dataset="mitdb" />);

    const recordSelect = card.getByLabelText("Record");
    expect(recordSelect).toBeEnabled();
    const recordOptions = within(recordSelect)
      .getAllByRole("option")
      .map((opt) => opt.value);

    expect(recordOptions).toEqual(["", "100", "101"]);
  });

  // Checks controlled input updates, dataset selection resetting record, record selection, and submit.
  test("calls setLabel, setDataset (resetting record), setRecord, and onSubmit", async () => {
    const user = userEvent.setup();
    let currentLabel = "";
    let currentDataset = "";
    let currentRecord = "";

    const setLabel = vi.fn((nextValue) => {
      currentLabel = nextValue;
      rerender(renderCurrent());
    });
    const setDataset = vi.fn((nextValue) => {
      currentDataset = nextValue;
      currentRecord = "";
      rerender(renderCurrent());
    });
    const setRecord = vi.fn((nextValue) => {
      currentRecord = nextValue;
      rerender(renderCurrent());
    });
    const onSubmit = vi.fn((e) => e.preventDefault());

    const renderCurrent = () => (
      <RegisterPatientCard
        label={currentLabel}
        setLabel={setLabel}
        dataset={currentDataset}
        setDataset={setDataset}
        record={currentRecord}
        setRecord={setRecord}
        registering={false}
        error={null}
        created={null}
        onSubmit={onSubmit}
        records={SAMPLE_RECORDS}
        isLoadingRecords={false}
      />
    );

    const { card, rerender } = renderCard({
      label: currentLabel,
      setLabel,
      setDataset: vi.fn(),
      setRecord: vi.fn(),
      onSubmit,
      dataset: currentDataset,
      record: currentRecord,
    });

    rerender(renderCurrent());

    await user.type(card.getByLabelText("Patient identifier"), "P-004");
    expect(setLabel).toHaveBeenLastCalledWith("P-004");

    await user.selectOptions(card.getByLabelText("Dataset"), "mitdb");
    expect(setDataset).toHaveBeenCalledWith("mitdb");
    expect(setRecord).toHaveBeenCalledWith("");

    await user.selectOptions(card.getByLabelText("Record"), "100");
    expect(setRecord).toHaveBeenCalledWith("100");

    await user.click(card.getByRole("button", { name: "Register" }));
    expect(onSubmit).toHaveBeenCalledTimes(1);
  });

  // Checks that selects remain disabled while records are loading or empty.
  test("disables selects while loading records or when no records exist", () => {
    const { card, rerender, props } = renderCard({ isLoadingRecords: true });
    expect(card.getByLabelText("Dataset")).toBeDisabled();
    expect(card.getByLabelText("Dataset")).toHaveTextContent("Loading datasets...");

    rerender(<RegisterPatientCard {...props} isLoadingRecords={false} records={[]} />);
    expect(card.getByLabelText("Dataset")).toBeDisabled();
  });

  // Checks error alert rendering, created patient status, and submit button disabled state while registering.
  test("renders error alert, created status, and registering loading state", () => {
    const { card, rerender, props } = renderCard({
      error: "Record not found",
      created: { label: "P-004", state: "IDLE" },
      registering: true,
    });

    expect(card.getByRole("alert")).toHaveTextContent("Record not found");
    expect(card.getByRole("status")).toHaveTextContent("P-004");
    expect(card.getByRole("status")).toHaveTextContent("IDLE");

    const submitBtn = card.getByRole("button", { name: "Registering..." });
    expect(submitBtn).toBeDisabled();

    rerender(<RegisterPatientCard {...props} registering={false} />);
    expect(card.getByRole("button", { name: "Register" })).toBeEnabled();
  });
});

//#endregion