/**
 * COMPONENT (CREATE CLINICIAN CARD)
 * Description: Card form for creating a new clinician account and displaying the one-time password.
 * Responsibility: Captures name, email, and generated password inputs, submits creation, and renders feedback.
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
 * Render the card form used to create a clinician account.
 *
 * @param {object} props - Component props.
 * @param {string} props.name - Clinician full name input value.
 * @param {(value: string) => void} props.setName - Setter for the clinician full name.
 * @param {string} props.email - Clinician email input value.
 * @param {(value: string) => void} props.setEmail - Setter for the clinician email.
 * @param {string} props.password - Password value passed to the password field.
 * @param {(value: string) => void} props.setPassword - Setter for the password value.
 * @param {boolean} props.creating - Whether creation is currently in progress.
 * @param {string | null | undefined} props.error - Error message shown when creation fails.
 * @param {{ email: string, password: string } | null | undefined} props.created - Newly created clinician details containing one-time password.
 * @param {(event: import("react").FormEvent<HTMLFormElement>) => void} props.onSubmit - Form submit handler.
 * @returns {import("react").JSX.Element} The rendered create clinician card.
 */
export default function CreateClinicianCard({
  name,
  setName,
  email,
  setEmail,
  password,
  setPassword,
  creating,
  error,
  created,
  onSubmit,
}) {
  return (
    <section className="card op-card" aria-labelledby="op-create-title">
      <h3 id="op-create-title">Create clinician</h3>
      <form className="op-form" onSubmit={onSubmit}>
        <label>
          Full name
          <input
            name="full_name"
            type="text"
            autoComplete="off"
            value={name}
            onChange={(event) => setName(event.target.value)}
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
            required
          />
        </label>
        <PasswordField
          id="create-password"
          label="Password"
          value={password}
          onGenerate={() => setPassword(generatePassword())}
        />
        {error && <p role="alert" className="error">{error}</p>}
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
  );
}

//#endregion