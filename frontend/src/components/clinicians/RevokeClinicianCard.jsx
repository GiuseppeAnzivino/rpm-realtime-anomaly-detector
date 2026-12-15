/**
 * COMPONENT (REVOKE CLINICIAN CARD)
 * Description: Card form for revoking an active clinician account with two-step confirmation.
 * Responsibility: Displays selection and revocation status hints, requests confirmation, and triggers account revocation.
 * Independence: Pure UI component driven by props passed from the parent clinician management view.
 */

//#region Components

/**
 * Render the card form used to revoke a selected clinician account.
 *
 * @param {object} props - Component props.
 * @param {object | null | undefined} props.selected - Currently selected clinician record, if any.
 * @param {boolean} props.canEdit - Whether the selected clinician account can be revoked.
 * @param {boolean} props.confirm - Whether the two-step confirmation controls are visible.
 * @param {(value: boolean) => void} props.setConfirm - Setter toggling the confirmation state.
 * @param {boolean} props.revoking - Whether revocation is currently in progress.
 * @param {string | null | undefined} props.error - Error message shown when revocation fails.
 * @param {string | null | undefined} props.revokedName - Full name of the most recently revoked clinician.
 * @param {(event: object) => void} props.onAskConfirm - Form submit handler that requests confirmation.
 * @param {() => void} props.onConfirm - Handler that executes the revocation.
 * @returns {object} The rendered revoke clinician card.
 */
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

//#endregion