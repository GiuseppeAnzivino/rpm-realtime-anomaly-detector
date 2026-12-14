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