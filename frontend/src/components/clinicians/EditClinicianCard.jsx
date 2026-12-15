/**
 * COMPONENT (EDIT CLINICIAN CARD)
 * Description: Card form for editing an active clinician account and optionally resetting its password.
 * Responsibility: Displays editable name, email, and generated password fields when allowed, submits updates, and shows status feedback.
 * Independence: Relies on password generator utility, PasswordField, and parent-supplied form state handlers.
 */

//#region Import

// Utilities
import { generatePassword } from "../../utils/password.js";

// Components
import PasswordField from "../PasswordField.jsx";

//#endregion

//#region Components

/**
 * Render the card form used to edit a selected clinician account.
 *
 * @param {object} props - Component props.
 * @param {object | null | undefined} props.selected - Currently selected clinician record, if any.
 * @param {boolean} props.canEdit - Whether the selected clinician account can be modified.
 * @param {string} props.name - Clinician full name input value.
 * @param {(value: string) => void} props.setName - Setter for the clinician full name.
 * @param {string} props.email - Clinician email input value.
 * @param {(value: string) => void} props.setEmail - Setter for the clinician email.
 * @param {string} props.password - New password value passed to the password field.
 * @param {(value: string) => void} props.setPassword - Setter for the new password value.
 * @param {boolean} props.saving - Whether saving changes is currently in progress.
 * @param {string | null | undefined} props.error - Error message shown when saving fails.
 * @param {{ email: string, password?: string } | null | undefined} props.updated - Updated clinician details, including optional one-time password.
 * @param {(event: object) => void} props.onSubmit - Form submit handler.
 * @returns {object} The rendered edit clinician card.
 */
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

//#endregion