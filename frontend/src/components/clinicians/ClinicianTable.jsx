function statusOf(clinician) {
  if (clinician.revoked_at) return "revoked";
  return clinician.is_active ? "active" : "disabled";
}

function formatDate(value) {
  return value ? new Date(value).toLocaleString() : "—";
}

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