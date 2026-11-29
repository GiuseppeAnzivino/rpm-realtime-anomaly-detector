import { useEffect, useState } from "react";

import { useAuth } from "../context/AuthContext.jsx";
import {
  createClinician,
  listClinicians,
  updateClinician,
} from "../services/authService.js";
import { generatePassword } from "../utils/password.js";

/**
 * Contenuto della sezione "Clinician Management": a sinistra la tabella dei clinician
 * (scorrevole in verticale), a destra una scheda con il form di ogni operazione.
 * Collegati al backend: lista, creazione e modifica. Gli altri form non lo sono ancora.
 */

function statusOf(clinician) {
  if (clinician.revoked_at) return "revoked";
  return clinician.is_active ? "active" : "disabled";
}

function formatDate(value) {
  return value ? new Date(value).toLocaleString() : "—";
}

function listErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to view clinicians.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to load clinicians.";
}

function createErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to create clinicians.";
  if (error.status === 409) return "A user with this email already exists.";
  if (error.status === 422) return "Check the name and the email, then try again.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to create the clinician.";
}

function updateErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to edit clinicians.";
  if (error.status === 404) return "Clinician not found.";
  if (error.status === 409) {
    return error.message || "The change conflicts with an existing account.";
  }
  if (error.status === 422) return "Check the name, the email and the password, then try again.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to save the changes.";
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
 * Senza `onGenerate` il pulsante è disabilitato.
 */
function PasswordField({ id, label, value = "", onGenerate }) {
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
          value={value}
        />
        <button
          type="button"
          className="btn btn-neutral btn-icon"
          disabled={!onGenerate}
          onClick={onGenerate}
          aria-label="Generate password"
          title="Generate password"
        >
          <GenerateIcon />
        </button>
      </div>
    </div>
  );
}

export default function ClinicianAccounts() {
  const { accessToken } = useAuth();
  const [clinicians, setClinicians] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [selectedId, setSelectedId] = useState(null);
  const selected = clinicians.find((clinician) => clinician.user_id === selectedId);
  const canEdit = Boolean(selected) && !selected.revoked_at;

  const [createName, setCreateName] = useState("");
  const [createEmail, setCreateEmail] = useState("");
  const [createPassword, setCreatePassword] = useState("");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState("");
  const [created, setCreated] = useState(null);

  const [editName, setEditName] = useState("");
  const [editEmail, setEditEmail] = useState("");
  const [editPassword, setEditPassword] = useState("");
  const [saving, setSaving] = useState(false);
  const [updateError, setUpdateError] = useState("");
  const [updated, setUpdated] = useState(null);

  useEffect(() => {
    let cancelled = false;
    listClinicians(accessToken)
      .then((data) => {
        if (cancelled) return;
        setClinicians(data);
        setLoading(false);
      })
      .catch((error) => {
        if (cancelled) return;
        setLoadError(listErrorMessage(error));
        setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [accessToken, reloadKey]);

  function reload() {
    setLoading(true);
    setLoadError("");
    setReloadKey((key) => key + 1);
  }

  // selecting a row also fills the edit form with that clinician's data
  function handleSelect(clinician) {
    setSelectedId(clinician.user_id);
    setEditName(clinician.full_name);
    setEditEmail(clinician.email);
    setEditPassword("");
    setUpdateError("");
    setUpdated(null);
  }

  async function handleCreate(event) {
    event.preventDefault();
    setCreateError("");
    setCreated(null);
    if (!createPassword) {
      setCreateError("Generate a password first.");
      return;
    }
    setCreating(true);
    try {
      await createClinician(accessToken, {
        email: createEmail,
        fullName: createName,
        password: createPassword,
      });
      // keep the password on screen: it cannot be read again later
      setCreated({ email: createEmail, password: createPassword });
      setCreateName("");
      setCreateEmail("");
      setCreatePassword("");
      reload();
    } catch (error) {
      setCreateError(createErrorMessage(error));
    } finally {
      setCreating(false);
    }
  }

  async function handleUpdate(event) {
    event.preventDefault();
    setUpdateError("");
    setUpdated(null);

    // send only what changed
    const name = editName.trim();
    const changes = {};
    if (name !== selected.full_name) changes.fullName = name;
    if (editEmail !== selected.email) changes.email = editEmail;
    if (editPassword) changes.password = editPassword;
    if (Object.keys(changes).length === 0) {
      setUpdateError("Nothing to change.");
      return;
    }

    setSaving(true);
    try {
      await updateClinician(accessToken, selected.user_id, changes);
      // keep a new password on screen: it cannot be read again later
      setUpdated({ email: editEmail, password: changes.password ?? null });
      setEditName(name);
      setEditPassword("");
      reload();
    } catch (error) {
      setUpdateError(updateErrorMessage(error));
    } finally {
      setSaving(false);
    }
  }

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
          <button type="button" className="btn btn-neutral" onClick={reload}>Retry</button>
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
        onClick={() => handleSelect(clinician)}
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
            <tbody>{tableBody}</tbody>
          </table>
        </div>
      </aside>

      <div className="ops-grid">
        <section className="card op-card" aria-labelledby="op-create-title">
          <h3 id="op-create-title">Create clinician</h3>
          <form className="op-form" onSubmit={handleCreate}>
            <label>
              Full name
              <input
                name="full_name"
                type="text"
                autoComplete="off"
                value={createName}
                onChange={(event) => setCreateName(event.target.value)}
                required
              />
            </label>
            <label>
              Email
              <input
                name="email"
                type="email"
                autoComplete="off"
                value={createEmail}
                onChange={(event) => setCreateEmail(event.target.value)}
                required
              />
            </label>
            <PasswordField
              id="create-password"
              label="Password"
              value={createPassword}
              onGenerate={() => setCreatePassword(generatePassword())}
            />
            {createError && <p role="alert" className="error">{createError}</p>}
            {created && (
              <p role="status" className="hint">
                Clinician {created.email} created. Password, shown only now:{" "}
                <code>{created.password}</code>
              </p>
            )}
            <button type="submit" className="btn btn-create" disabled={creating}>
              {creating ? "Creating..." : "Create"}
            </button>
          </form>
        </section>

        <section className="card op-card" aria-labelledby="op-update-title">
          <h3 id="op-update-title">Edit clinician</h3>
          <form className="op-form" onSubmit={handleUpdate}>
            <p className="hint">
              {selected ? `Selected: ${selected.full_name}` : "Select a clinician in the table."}
            </p>
            {selected && !canEdit && (
              <p className="hint">A revoked account cannot be modified.</p>
            )}
            <label>
              Full name
              <input
                name="full_name"
                type="text"
                autoComplete="off"
                value={editName}
                onChange={(event) => setEditName(event.target.value)}
                disabled={!canEdit}
                required
              />
            </label>
            <label>
              Email
              <input
                name="email"
                type="email"
                autoComplete="off"
                value={editEmail}
                onChange={(event) => setEditEmail(event.target.value)}
                disabled={!canEdit}
                required
              />
            </label>
            <PasswordField
              id="update-password"
              label="New password"
              value={editPassword}
              onGenerate={canEdit ? () => setEditPassword(generatePassword()) : undefined}
            />
            {updateError && <p role="alert" className="error">{updateError}</p>}
            {updated && (
              <p role="status" className="hint">
                Clinician {updated.email} updated.
                {updated.password && (
                  <>
                    {" "}New password, shown only now: <code>{updated.password}</code>
                  </>
                )}
              </p>
            )}
            <button type="submit" className="btn btn-edit" disabled={!canEdit || saving}>
              {saving ? "Saving..." : "Save changes"}
            </button>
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