import { generatePassword } from "../../utils/password.js";
import PasswordField from "../PasswordField.jsx";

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