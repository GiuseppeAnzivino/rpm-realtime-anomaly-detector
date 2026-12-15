/**
 * COMPONENT (DELETE CLINICIAN CARD)
 * Description: Card form for permanently deleting a revoked clinician account with confirmation.
 * Responsibility: Shows selection and deletion eligibility hints, asks for confirmation, and triggers permanent removal.
 * Independence: Pure UI component driven by props passed from the parent clinician management view.
 */

//#region Components

/**
 * Render the card form used to permanently delete a clinician account.
 *
 * @param {object} props - Component props.
 * @param {object | null | undefined} props.selected - Currently selected clinician record, if any.
 * @param {boolean} props.canDelete - Whether the selected clinician account is eligible for deletion.
 * @param {boolean} props.confirm - Whether the two-step confirmation controls are visible.
 * @param {(value: boolean) => void} props.setConfirm - Setter toggling the confirmation state.
 * @param {boolean} props.deleting - Whether permanent deletion is currently in progress.
 * @param {string | null | undefined} props.error - Error message shown when deletion fails.
 * @param {string | null | undefined} props.deletedName - Full name of the most recently deleted clinician.
 * @param {(event: object) => void} props.onAskConfirm - Form submit handler that requests confirmation.
 * @param {() => void} props.onConfirm - Handler that executes the permanent deletion.
 * @returns {object} The rendered delete clinician card.
 */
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

//#endregion