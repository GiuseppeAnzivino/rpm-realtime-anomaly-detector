/**
 * COMPONENT (REGISTER PATIENT CARD)
 * Description: Card form for registering a new patient for ingestion and displaying creation status.
 * Responsibility: Captures patient identifier, dataset, and record inputs, submits creation, and renders feedback.
 * Independence: Relies on parent-supplied form state handlers without direct API calls.
 */

//#region Import

//#endregion

//#region Components

/**
 * Render the card form used to register a patient for ingestion.
 *
 * @param {object} props - Component props.
 * @param {string} props.label - Patient identifier input value.
 * @param {(value: string) => void} props.setLabel - Setter for the patient identifier.
 * @param {string} props.dataset - Selected dataset value.
 * @param {(value: string) => void} props.setDataset - Setter for the selected dataset.
 * @param {string} props.record - Selected record identifier value.
 * @param {(value: string) => void} props.setRecord - Setter for the selected record.
 * @param {boolean} props.registering - Whether patient registration is currently in progress.
 * @param {string | null | undefined} props.error - Error message shown when registration fails.
 * @param {object | null | undefined} props.created - Newly created patient payload.
 * @param {(event: import("react").FormEvent<HTMLFormElement>) => void} props.onSubmit - Form submit handler.
 * @returns {import("react").JSX.Element} The rendered register patient card.
 */
export default function RegisterPatientCard({
  label,
  setLabel,
  dataset,
  setDataset,
  record,
  setRecord,
  registering,
  error,
  created,
  onSubmit,
}) {
  return (
    <section className="card op-card" aria-labelledby="op-register-patient-title">
      <h3 id="op-register-patient-title">Register patient</h3>
      <form className="op-form" onSubmit={onSubmit}>
        <label>
          Patient identifier
          <input
            name="label"
            type="text"
            autoComplete="off"
            value={label}
            onChange={(event) => setLabel(event.target.value)}
            required
          />
        </label>
        <label>
          Dataset
          <select
            name="dataset"
            value={dataset}
            onChange={(event) => {
              setDataset(event.target.value);
              setRecord("");
            }}
            required
          >
            <option value="">Select dataset</option>
            <option value="mitdb">mitdb</option>
            <option value="bidmc">bidmc</option>
          </select>
        </label>
        <label>
          Record
          <select
            name="record"
            value={record}
            onChange={(event) => setRecord(event.target.value)}
            disabled={!dataset}
            required
          >
            <option value="">Select record</option>
            {dataset === "mitdb" && (
              <>
                <option value="mitdb/100">100</option>
                <option value="mitdb/101">101</option>
              </>
            )}
            {dataset === "bidmc" && (
              <option value="bidmc/bidmc01">bidmc01</option>
            )}
          </select>
        </label>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        {created && (
          <p role="status" className="hint">
            Patient {created.label ?? label} registered (state:{" "}
            <code>{created.state ?? "IDLE"}</code>).
          </p>
        )}
        <button type="submit" className="btn btn-create" disabled={registering}>
          {registering ? "Registering..." : "Register"}
        </button>
      </form>
    </section>
  );
}

//#endregion