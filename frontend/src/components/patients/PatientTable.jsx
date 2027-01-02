/**
 * COMPONENT (PATIENT TABLE)
 * Description: Table displaying registered patients with selection, retry, and expandable clinician assignments.
 * Responsibility: Renders loading, error, empty, and patient rows, notifies row selection or retry clicks, and shows assigned clinicians.
 * Independence: Pure presentational component driven entirely by props.
 */

//#region Import

import { Fragment, useState } from "react";

//#endregion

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
 * @param {Record<string, Array<object>>} [props.assignmentsByPatient] - Cached assignments keyed by patient_id.
 * @param {string | null | undefined} [props.assignmentsLoadingId] - Patient ID currently loading assignments.
 * @param {Record<string, string>} [props.assignmentsErrorByPatient] - Assignment load errors keyed by patient_id.
 * @param {(patientId: string) => void} [props.onToggleAssignments] - Callback invoked to load assignments when expanding a row.
 * @returns {import("react").JSX.Element} The rendered patient table card.
 */
export default function PatientTable({
  patients,
  loading,
  loadError,
  selectedId,
  onSelect,
  onRetry,
  assignmentsByPatient = {},
  assignmentsLoadingId = null,
  assignmentsErrorByPatient = {},
  onToggleAssignments,
}) {
  const [expandedPatientId, setExpandedPatientId] = useState(null);
  const colSpan = 8;

  /**
   * Toggle the expandable clinician assignments row for a patient.
   *
   * @param {import("react").MouseEvent} event - Click event from the toggle control.
   * @param {object} patient - Patient record for the clicked row.
   */
  function handleToggle(event, patient) {
    event.stopPropagation();
    const nextId =
      expandedPatientId === patient.patient_id ? null : patient.patient_id;
    setExpandedPatientId(nextId);
    if (nextId && onToggleAssignments) {
      onToggleAssignments(patient.patient_id);
    }
  }

  let tableBody;
  if (loading) {
    tableBody = (
      <tr>
        <td colSpan={colSpan} className="empty">Loading patients...</td>
      </tr>
    );
  } else if (loadError) {
    tableBody = (
      <tr>
        <td colSpan={colSpan} className="empty">
          <p role="alert" className="error">{loadError}</p>
          <button type="button" className="btn btn-neutral" onClick={onRetry}>Retry</button>
        </td>
      </tr>
    );
  } else if (patients.length === 0) {
    tableBody = (
      <tr>
        <td colSpan={colSpan} className="empty">No patients yet.</td>
      </tr>
    );
  } else {
    tableBody = patients.map((patient) => {
      const stateLabel = ingestionStateOf(patient);
      const isExpanded = expandedPatientId === patient.patient_id;
      const hasCached = Object.prototype.hasOwnProperty.call(
        assignmentsByPatient,
        patient.patient_id
      );
      const clinicians = assignmentsByPatient[patient.patient_id] ?? [];
      const isLoadingClinicians = assignmentsLoadingId === patient.patient_id;
      const cliniciansError = assignmentsErrorByPatient[patient.patient_id];
      const signalsCount = Array.isArray(patient.signals) ? patient.signals.length : 0;

      return (
        <Fragment key={patient.patient_id}>
          <tr
            className={patient.patient_id === selectedId ? "selected" : undefined}
            onClick={() => onSelect(patient)}
          >
            <td>{patient.label}</td>
            <td>{patient.source_record}</td>
            <td title={patient.patient_id}>{patient.patient_id.slice(0, 8)}</td>
            <td title={formatSignals(patient.signals)}>{formatSignals(patient.signals)}</td>
            <td>{signalsCount}</td>
            <td>
              <span className={`badge badge-${stateLabel}`}>
                {stateLabel}
              </span>
            </td>
            <td>{formatDate(patient.registered_at)}</td>
            <td>
              <button
                type="button"
                className="assignment-toggle"
                aria-expanded={isExpanded}
                aria-controls={`assignments-${patient.patient_id}`}
                onClick={(event) => handleToggle(event, patient)}
              >
                {isExpanded
                  ? "Hide"
                  : hasCached
                    ? `Clinicians (${clinicians.length})`
                    : "Clinicians"}
              </button>
            </td>
          </tr>

          {isExpanded && (
            <tr id={`assignments-${patient.patient_id}`} className="assignment-drawer-row">
              <td colSpan={colSpan}>
                <div className="assignment-drawer">
                  {isLoadingClinicians ? (
                    <p className="muted">Loading assigned clinicians...</p>
                  ) : cliniciansError ? (
                    <p role="alert" className="error">{cliniciansError}</p>
                  ) : clinicians.length === 0 ? (
                    <p className="muted">No clinicians assigned.</p>
                  ) : (
                    <ul className="assigned-clinicians-list">
                      {clinicians.map((clinician) => (
                        <li key={clinician.id} className="assigned-clinician-item">
                          <div className="assigned-clinician-row">
                            <span className="clinician-name">{clinician.label}</span>
                            {clinician.assignedAt && (
                              <span className="assigned-at muted">
                                {formatDate(clinician.assignedAt)}
                              </span>
                            )}
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </td>
            </tr>
          )}
        </Fragment>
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
              <th scope="col">Ch.</th>
              <th scope="col">State</th>
              <th scope="col">Registered</th>
              <th scope="col">Assignments</th>
            </tr>
          </thead>
          <tbody>{tableBody}</tbody>
        </table>
      </div>
    </aside>
  );
}

//#endregion