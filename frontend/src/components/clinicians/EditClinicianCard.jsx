import { generatePassword } from "../../utils/password.js";
import PasswordField from "../PasswordField.jsx";

export default function EditClinicianCard({
  selected,
  canEdit,
  name,
  setName,
  email,
  setEmail,
  password,
  setPassword,
  saving,
  error,
  updated,
  onSubmit,
}) {
  return (
    <section className="card op-card" aria-labelledby="op-update-title">
      <h3 id="op-update-title">Edit clinician</h3>
      <form className="op-form" onSubmit={onSubmit}>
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
            value={name}
            onChange={(event) => setName(event.target.value)}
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
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            disabled={!canEdit}
            required
          />
        </label>
        <PasswordField
          id="update-password"
          label="New password"
          value={password}
          onGenerate={canEdit ? () => setPassword(generatePassword()) : undefined}
        />
        {error && <p role="alert" className="error">{error}</p>}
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
  );
}