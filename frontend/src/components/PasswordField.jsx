/**
 * COMPONENT (PASSWORD FIELD)
 * Description: Read-only password input paired with an icon button to generate a password.
 * Responsibility: Displays the current password value and triggers password generation when enabled.
 * Independence: Pure presentational component with no external service or context dependencies.
 */

//#region Icons

/**
 * Render the refresh-style icon for password generation.
 *
 * @returns {import("react").JSX.Element} Decorative SVG icon element.
 */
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

//#endregion

//#region Components

/**
 * Render a read-only password field with a password generation button.
 *
 * @param {object} props - Component props.
 * @param {string} props.id - Input identifier linked to the label element.
 * @param {string} props.label - Visible label text for the password field.
 * @param {string} [props.value=""] - Current password value shown in the input.
 * @param {(() => void) | undefined} props.onGenerate - Callback invoked on button click; disables the button when omitted.
 * @returns {import("react").JSX.Element} The rendered password field.
 */
export default function PasswordField({ id, label, value = "", onGenerate }) {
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

//#endregion