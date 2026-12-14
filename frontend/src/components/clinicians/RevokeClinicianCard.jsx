export default function RevokeClinicianCard({
  selected,
  canEdit,
  confirm,
  setConfirm,
  revoking,
  error,
  revokedName,
  onAskConfirm,
  onConfirm,
}) {
  return (
    <section className="card op-card" aria-labelledby="op-revoke-title">
      <h3 id="op-revoke-title">Revoke clinician</h3>
      <form className="op-form" onSubmit={onAskConfirm}>
        <p className="hint">
          {selected ? `Selected: ${selected.full_name}` : "Select a clinician in the table."}
        </p>
        {selected && !canEdit && <p className="hint">This account is already revoked.</p>}
        <p className="hint">
          The account is disabled and all its sessions are closed. This cannot be undone.
        </p>
        {error && <p role="alert" className="error">{error}</p>}
        {revokedName && (
          <p role="status" className="hint">Clinician {revokedName} revoked.</p>
        )}
        {confirm && canEdit ? (
          <>
            <p className="hint">Revoke {selected.full_name}? This cannot be undone.</p>
            <div className="confirm-row">
              <button
                type="button"
                className="btn btn-danger"
                onClick={onConfirm}
                disabled={revoking}
              >
                {revoking ? "Revoking..." : "Confirm revoke"}
              </button>
              <button
                type="button"
                className="btn btn-neutral"
                onClick={() => setConfirm(false)}
                disabled={revoking}
              >
                Cancel
              </button>
            </div>
          </>
        ) : (
          <button type="submit" className="btn btn-danger" disabled={!canEdit}>
            Revoke
          </button>
        )}
      </form>
    </section>
  );
}