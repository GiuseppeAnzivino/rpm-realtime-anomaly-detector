/**
 * COMPONENT (CLINICIAN TABLE)
 * Description: Table displaying clinician accounts with selection and retry support.
 * Responsibility: Renders loading, error, empty, and clinician rows and notifies row selection or retry clicks.
 * Independence: Pure presentational component driven entirely by props.
 */

//#region Helpers

/**
 * Determine the display status label for a clinician record.
 *
 * @param {object} clinician - Clinician account object from the backend.
 * @returns {string} Status label ("revoked", "active", or "disabled").
 */
function statusOf(clinician) {
  // Revoked takes precedence over is_active so revoked accounts do not appear active.
  if (clinician.revoked_at) return "revoked";
  return clinician.is_active ? "active" : "disabled";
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
 * Render the clinicians table inside a card container.
 *
 * @param {object} props - Component props.
 * @param {Array<object>} props.clinicians - List of clinician records to display.
 * @param {boolean} props.loading - Whether the clinician list is currently loading.
 * @param {string | null | undefined} props.loadError - Error message when loading fails.
 * @param {string | number | null | undefined} props.selectedId - Identifier of the currently selected clinician.
 * @param {(clinician: object) => void} props.onSelect - Callback invoked when a clinician row is clicked.
 * @param {() => void} props.onRetry - Callback invoked when retrying after a load error.
 * @returns {import("react").JSX.Element} The rendered clinician table card.
 */
export default function ClinicianTable({
  clinicians,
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
        <td colSpan={6} className="empty">Loading clinicians...</td>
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
  } else if (clinicians.length === 0) {
    tableBody = (
      <tr>
        <td colSpan={6} className="empty">No clinicians yet.</td>
      </tr>
    );
  } else {
    tableBody = clinicians.map((clinician) => (
      <tr
        key={clinician.user_id}
        className={clinician.user_id === selectedId ? "selected" : undefined}
        onClick={() => onSelect(clinician)}
      >
        <td>{clinician.full_name}</td>
        <td>{clinician.email}</td>
        <td title={clinician.user_id}>{clinician.user_id.slice(0, 8)}</td>
        <td>
          <span className={`badge badge-${statusOf(clinician)}`}>
            {statusOf(clinician)}
          </span>
        </td>
        <td>{formatDate(clinician.created_at)}</td>
        <td>{formatDate(clinician.revoked_at)}</td>
      </tr>
    ));
  }

  return (
    <aside className="card accounts-list" aria-labelledby="list-title">
      <h3 id="list-title">Clinicians</h3>
      <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th scope="col">Name</th>
              <th scope="col">Email</th>
              <th scope="col">ID</th>
              <th scope="col">Status</th>
              <th scope="col">Created</th>
              <th scope="col">Revoked</th>
            </tr>
          </thead>
          <tbody>{tableBody}</tbody>
        </table>
      </div>
    </aside>
  );
}

//#endregion