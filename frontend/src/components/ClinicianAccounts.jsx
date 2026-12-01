import { useEffect, useState } from "react";

import { useAuth } from "../context/AuthContext.jsx";
import {
  createClinician,
  getRetention,
  listClinicians,
  purgeClinicians,
  revokeClinician,
  setRetention,
  updateClinician,
} from "../services/authService.js";
import { generatePassword } from "../utils/password.js";

/**
 * Contenuto della sezione "Clinician Management": a sinistra la tabella dei clinician
 * (scorrevole in verticale), a destra una scheda con il form di ogni operazione.
 * Tutte le operazioni sono collegate al backend: lista, creazione, modifica,
 * revoca, periodo di retention e purge.
 */

const MIN_RETENTION_DAYS = 1;
const MAX_RETENTION_DAYS = 3650;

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

function revokeErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to revoke clinicians.";
  if (error.status === 404) return "Clinician not found.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to revoke the clinician.";
}

function retentionLoadErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to view the retention period.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to load the retention period.";
}

function retentionSaveErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to change the retention period.";
  if (error.status === 422) return "Enter a whole number between 1 and 3650.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to save the retention period.";
}

function retentionSavedMessage(days) {
  if (days === null || days === undefined) return "Automatic purge disabled.";
  return `Revoked accounts are kept for ${days} ${days === 1 ? "day" : "days"}.`;
}

function purgeErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to purge clinicians.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to purge the clinicians.";
}

function purgeResultMessage(deleted) {
  if (deleted === 0) {
    return "No accounts were deleted: none has passed the retention period, or the period is disabled.";
  }
  return `${deleted} ${deleted === 1 ? "account" : "accounts"} deleted.`;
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

  const [confirmRevoke, setConfirmRevoke] = useState(false);
  const [revoking, setRevoking] = useState(false);
  const [revokeError, setRevokeError] = useState("");
  const [revokedName, setRevokedName] = useState("");

  // the input holds a string: "" means "disabled"
  const [retentionDays, setRetentionDays] = useState("");
  const [retentionLoading, setRetentionLoading] = useState(true);
  const [savingRetention, setSavingRetention] = useState(false);
  const [retentionError, setRetentionError] = useState("");
  const [retentionSaved, setRetentionSaved] = useState("");

  const [confirmPurge, setConfirmPurge] = useState(false);
  const [purging, setPurging] = useState(false);
  const [purgeError, setPurgeError] = useState("");
  const [purgeResult, setPurgeResult] = useState("");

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

  useEffect(() => {
    let cancelled = false;
    getRetention(accessToken)
      .then((data) => {
        if (cancelled) return;
        const days = data.revoked_retention_days;
        setRetentionDays(days === null || days === undefined ? "" : String(days));
        setRetentionLoading(false);
      })
      .catch((error) => {
        if (cancelled) return;
        setRetentionError(retentionLoadErrorMessage(error));
        setRetentionLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [accessToken]);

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
    setConfirmRevoke(false);
    setRevokeError("");
    setRevokedName("");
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

  function askRevokeConfirmation(event) {
    event.preventDefault();
    setRevokeError("");
    setRevokedName("");
    setConfirmRevoke(true);
  }

  async function handleRevoke() {
    const { user_id: userId, full_name: name } = selected;
    setRevoking(true);
    try {
      await revokeClinician(accessToken, userId);
      setRevokedName(name);
      reload();
    } catch (error) {
      setRevokeError(revokeErrorMessage(error));
    } finally {
      setConfirmRevoke(false);
      setRevoking(false);
    }
  }

  async function handleSaveRetention(event) {
    event.preventDefault();
    setRetentionError("");
    setRetentionSaved("");

    // empty means "disable the automatic purge"
    const text = retentionDays.trim();
    let days = null;
    if (text !== "") {
      days = Number(text);
      if (!Number.isInteger(days) || days < MIN_RETENTION_DAYS || days > MAX_RETENTION_DAYS) {
        setRetentionError("Enter a whole number between 1 and 3650.");
        return;
      }
    }

    setSavingRetention(true);
    try {
      const result = await setRetention(accessToken, days);
      const saved = result.revoked_retention_days;
      setRetentionDays(saved === null || saved === undefined ? "" : String(saved));
      setRetentionSaved(retentionSavedMessage(saved));
    } catch (error) {
      setRetentionError(retentionSaveErrorMessage(error));
    } finally {
      setSavingRetention(false);
    }
  }

  function askPurgeConfirmation(event) {
    event.preventDefault();
    setPurgeError("");
    setPurgeResult("");
    setConfirmPurge(true);
  }

  async function handlePurge() {
    setPurging(true);
    try {
      const result = await purgeClinicians(accessToken);
      setPurgeResult(purgeResultMessage(result.deleted));
      // a purged account may have been the selected one
      setSelectedId(null);
      setEditName("");
      setEditEmail("");
      setEditPassword("");
      reload();
    } catch (error) {
      setPurgeError(purgeErrorMessage(error));
    } finally {
      setConfirmPurge(false);
      setPurging(false);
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
          <form className="op-form" onSubmit={askRevokeConfirmation}>
            <p className="hint">
              {selected ? `Selected: ${selected.full_name}` : "Select a clinician in the table."}
            </p>
            {selected && !canEdit && <p className="hint">This account is already revoked.</p>}
            <p className="hint">
              The account is disabled and all its sessions are closed. This cannot be undone.
            </p>
            {revokeError && <p role="alert" className="error">{revokeError}</p>}
            {revokedName && (
              <p role="status" className="hint">Clinician {revokedName} revoked.</p>
            )}
            {confirmRevoke && canEdit ? (
              <>
                <p className="hint">Revoke {selected.full_name}? This cannot be undone.</p>
                <div className="confirm-row">
                  <button
                    type="button"
                    className="btn btn-danger"
                    onClick={handleRevoke}
                    disabled={revoking}
                  >
                    {revoking ? "Revoking..." : "Confirm revoke"}
                  </button>
                  <button
                    type="button"
                    className="btn btn-neutral"
                    onClick={() => setConfirmRevoke(false)}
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

        <section className="card op-card" aria-labelledby="op-retention-title">
          <h3 id="op-retention-title">Retention period</h3>
          <form className="op-form" onSubmit={handleSaveRetention} noValidate>
            <label>
              Days to keep revoked accounts
              <input
                name="days"
                type="number"
                min={MIN_RETENTION_DAYS}
                max={MAX_RETENTION_DAYS}
                placeholder="Disabled"
                value={retentionDays}
                onChange={(event) => setRetentionDays(event.target.value)}
                disabled={retentionLoading || savingRetention}
              />
            </label>
            <p className="hint">Leave empty to disable the automatic purge.</p>
            {retentionError && <p role="alert" className="error">{retentionError}</p>}
            {retentionSaved && <p role="status" className="hint">{retentionSaved}</p>}
            <button
              type="submit"
              className="btn btn-neutral"
              disabled={retentionLoading || savingRetention}
            >
              {savingRetention ? "Saving..." : "Save period"}
            </button>
          </form>
        </section>

        <section className="card op-card" aria-labelledby="op-purge-title">
          <h3 id="op-purge-title">Purge now</h3>
          <form className="op-form" onSubmit={askPurgeConfirmation}>
            <p className="hint">
              Permanently deletes revoked clinicians older than the retention period.
              Does nothing if the period is disabled.
            </p>
            {purgeError && <p role="alert" className="error">{purgeError}</p>}
            {purgeResult && <p role="status" className="hint">{purgeResult}</p>}
            {confirmPurge ? (
              <>
                <p className="hint">Delete the expired revoked accounts for good?</p>
                <div className="confirm-row">
                  <button
                    type="button"
                    className="btn btn-warn"
                    onClick={handlePurge}
                    disabled={purging}
                  >
                    {purging ? "Purging..." : "Confirm purge"}
                  </button>
                  <button
                    type="button"
                    className="btn btn-neutral"
                    onClick={() => setConfirmPurge(false)}
                    disabled={purging}
                  >
                    Cancel
                  </button>
                </div>
              </>
            ) : (
              <button type="submit" className="btn btn-warn">Purge now</button>
            )}
          </form>
        </section>
      </div>
    </div>
  );
}