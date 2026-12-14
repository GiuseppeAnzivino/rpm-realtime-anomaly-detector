export default function DeleteClinicianCard({
  selected,
  canDelete,
  confirm,
  setConfirm,
  deleting,
  error,
  deletedName,
  onAskConfirm,
  onConfirm,
}) {
  return (
    <section className="card op-card" aria-labelledby="op-delete-title">
      <h3 id="op-delete-title">Delete clinician</h3>
      <form className="op-form" onSubmit={onAskConfirm}>
        <p className="hint">
          {selected ? `Selected: ${selected.full_name}` : "Select a clinician in the table."}
        </p>
        {selected && !canDelete && (
          <p className="hint">Only a revoked account can be deleted.</p>
        )}
        <p className="hint">
          The account and its data are permanently removed. This cannot be undone.
        </p>
        {error && <p role="alert" className="error">{error}</p>}
        {deletedName && (
          <p role="status" className="hint">Clinician {deletedName} deleted.</p>
        )}
        {confirm && canDelete ? (
          <>
            <p className="hint">Delete {selected.full_name} for good?</p>
            <div className="confirm-row">
              <button
                type="button"
                className="btn btn-danger"
                onClick={onConfirm}
                disabled={deleting}
              >
                {deleting ? "Deleting..." : "Confirm delete"}
              </button>
              <button
                type="button"
                className="btn btn-neutral"
                onClick={() => setConfirm(false)}
                disabled={deleting}
              >
                Cancel
              </button>
            </div>
          </>
        ) : (
          <button type="submit" className="btn btn-danger" disabled={!canDelete}>
            Delete
          </button>
        )}
      </form>
    </section>
  );
}