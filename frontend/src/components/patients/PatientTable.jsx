/**
 * COMPONENT (PATIENT TABLE)
 * Description: Table displaying registered patients with selection and retry support.
 * Responsibility: Renders loading, error, empty, and patient rows and notifies row selection or retry clicks.
 * Independence: Pure presentational component driven entirely by props.
 */

//#region Helpers

/**
 * Normalize the ingestion state label for display and badge styling.
 *
 * @param {object} patient - Patient record object from the backend.
 * @returns {string} Lowercase ingestion state label (defaults to "idle").
 */
function ingestionStateOf(patient) {
  return (patient.ingestion_state || "idle").toLowerCase();
}

/**
 * Format signal channel codes for compact display in the table.
 *
 * @param {Array<string> | null | undefined} signals - Channel codes attached to the patient.
 * @returns {string} Comma-separated signal list or a dash when empty.
 */
function formatSignals(signals) {
  return Array.isArray(signals) && signals.length > 0 ? signals.join(", ") : "—";
}

/**
 * Format an ISO date string for display, or a dash when missing.
 *
 * @param {string | null | undefined} value - Date string to format.
 * @returns {string} Localized date and time string, or a dash.
 */
function formatDate(value) {
  return value ? new Date(value).toLocaleString() : "—";
}

//#endregion

//#region Components

/**
 * Render the patients table inside a card container.
 *
 * @param {object} props - Component props.
 * @param {Array<object>} props.patients - List of patient records to display.
 * @param {boolean} props.loading - Whether the patient list is currently loading.
 * @param {string | null | undefined} props.loadError - Error message when loading fails.
 * @param {string | null | undefined} props.selectedId - Identifier of the currently selected patient.
 * @param {(patient: object) => void} props.onSelect - Callback invoked when a patient row is clicked.
 * @param {() => void} props.onRetry - Callback invoked when retrying after a load error.
 * @returns {import("react").JSX.Element} The rendered patient table card.
 */
export default function PatientTable({
  patients,
  loading,
  loadError,
  selectedId,
  onSelect,
  onRetry,
}) {
  let tableBody;
  if (loading) {
    tableBody = (
      <tr>
        <td colSpan={6} className="empty">Loading patients...</td>
      </tr>
    );
  } else if (loadError) {
    tableBody = (
      <tr>
        <td colSpan={6} className="empty">
          <p role="alert" className="error">{loadError}</p>
          <button type="button" className="btn btn-neutral" onClick={onRetry}>Retry</button>
        </td>
      </tr>
    );
  } else if (patients.length === 0) {
    tableBody = (
      <tr>
        <td colSpan={6} className="empty">No patients yet.</td>
      </tr>
    );
  } else {
    tableBody = patients.map((patient) => {
      const stateLabel = ingestionStateOf(patient);
      return (
        <tr
          key={patient.patient_id}
          className={patient.patient_id === selectedId ? "selected" : undefined}
          onClick={() => onSelect(patient)}
        >
          <td>{patient.label}</td>
          <td>{patient.source_record}</td>
          <td title={patient.patient_id}>{patient.patient_id.slice(0, 8)}</td>
          <td title={formatSignals(patient.signals)}>{formatSignals(patient.signals)}</td>
          <td>
            <span className={`badge badge-${stateLabel}`}>
              {stateLabel}
            </span>
          </td>
          <td>{formatDate(patient.registered_at)}</td>
        </tr>
      );
    });
  }

  return (
    <aside className="card accounts-list" aria-labelledby="patients-list-title">
      <h3 id="patients-list-title">Patients</h3>
      <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th scope="col">Label</th>
              <th scope="col">Record</th>
              <th scope="col">ID</th>
              <th scope="col">Signals</th>
              <th scope="col">State</th>
              <th scope="col">Registered</th>
            </tr>
          </thead>
          <tbody>{tableBody}</tbody>
        </table>
      </div>
    </aside>
  );
}

//#endregion