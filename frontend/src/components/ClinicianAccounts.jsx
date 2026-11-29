import { useState } from "react";

/**
 * Contenuto della sezione "Clinician Management": a sinistra la tabella dei clinician
 * (scorrevole in verticale), a destra una scheda con il form di ogni operazione.
 * I form non sono ancora collegati al backend.
 */

function statusOf(clinician) {
  if (clinician.revoked_at) return "revoked";
  return clinician.is_active ? "active" : "disabled";
}

function formatDate(value) {
  return value ? new Date(value).toLocaleString() : "—";
}

function ignoreSubmit(event) {
  event.preventDefault();
}

function GenerateIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="18"
      height="18"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <polyline points="23 4 23 10 17 10" />
      <polyline points="1 20 1 14 7 14" />
      <path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15" />
    </svg>
  );
}

/**
 * Campo password di sola lettura con pulsante a icona per generarla.
 * Il pulsante è disabilitato finché la generazione non è implementata.
 */
function PasswordField({ id, label }) {
  return (
    <div className="password-field">
      <label htmlFor={id}>{label}</label>
      <div className="password-row">
        <input
          id={id}
          name="password"
          type="text"
          readOnly
          autoComplete="off"
          placeholder="Generate a password"
        />
        <button
          type="button"
          className="btn btn-neutral btn-icon"
          disabled
          aria-label="Generate password"
          title="Generate password"
        >
          <GenerateIcon />
        </button>
      </div>
    </div>
  );
}

export default function ClinicianAccounts({ clinicians = [] }) {
  const [selectedId, setSelectedId] = useState(null);
  const selected = clinicians.find((clinician) => clinician.user_id === selectedId);

  return (
    <div className="accounts-layout">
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
            <tbody>
              {clinicians.length === 0 ? (
                <tr>
                  <td colSpan={6} className="empty">No clinicians yet.</td>
                </tr>
              ) : (
                clinicians.map((clinician) => (
                  <tr
                    key={clinician.user_id}
                    className={clinician.user_id === selectedId ? "selected" : undefined}
                    onClick={() => setSelectedId(clinician.user_id)}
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
                ))
              )}
            </tbody>
          </table>
        </div>
      </aside>

      <div className="ops-grid">
        <section className="card op-card" aria-labelledby="op-create-title">
          <h3 id="op-create-title">Create clinician</h3>
          <form className="op-form" onSubmit={ignoreSubmit}>
            <label>Full name<input name="full_name" type="text" autoComplete="off" /></label>
            <label>Email<input name="email" type="email" autoComplete="off" /></label>
            <PasswordField id="create-password" label="Password" />
            <button type="submit" className="btn btn-create">Create</button>
          </form>
        </section>

        <section className="card op-card" aria-labelledby="op-update-title">
          <h3 id="op-update-title">Edit clinician</h3>
          <form className="op-form" onSubmit={ignoreSubmit}>
            <p className="hint">
              {selected ? `Selected: ${selected.full_name}` : "Select a clinician in the table."}
            </p>
            <label>Full name<input name="full_name" type="text" autoComplete="off" /></label>
            <label>Email<input name="email" type="email" autoComplete="off" /></label>
            <PasswordField id="update-password" label="New password" />
            <button type="submit" className="btn btn-edit" disabled={!selected}>Save changes</button>
          </form>
        </section>

        <section className="card op-card" aria-labelledby="op-revoke-title">
          <h3 id="op-revoke-title">Revoke clinician</h3>
          <form className="op-form" onSubmit={ignoreSubmit}>
            <p className="hint">
              {selected ? `Selected: ${selected.full_name}` : "Select a clinician in the table."}
            </p>
            <p className="hint">
              The account is disabled and all its sessions are closed. This cannot be undone.
            </p>
            <button type="submit" className="btn btn-danger" disabled={!selected}>Revoke</button>
          </form>
        </section>

        <section className="card op-card" aria-labelledby="op-retention-title">
          <h3 id="op-retention-title">Retention period</h3>
          <form className="op-form" onSubmit={ignoreSubmit}>
            <label>
              Days to keep revoked accounts
              <input name="days" type="number" min="1" max="3650" placeholder="Disabled" />
            </label>
            <p className="hint">Leave empty to disable the automatic purge.</p>
            <button type="submit" className="btn btn-neutral">Save period</button>
          </form>
        </section>

        <section className="card op-card" aria-labelledby="op-purge-title">
          <h3 id="op-purge-title">Purge now</h3>
          <form className="op-form" onSubmit={ignoreSubmit}>
            <p className="hint">
              Permanently deletes revoked clinicians older than the retention period.
              Does nothing if the period is disabled.
            </p>
            <button type="submit" className="btn btn-warn">Purge now</button>
          </form>
        </section>
      </div>
    </div>
  );
}