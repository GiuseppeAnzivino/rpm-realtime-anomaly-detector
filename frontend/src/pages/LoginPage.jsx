import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

const HOME_BY_ROLE = {
  admin: "/admin",
  clinician: "/clinician",
};

function errorMessage(error) {
  if (error.status === 401) return "Invalid email or password";
  if (error.status === 0) return "Unable to reach the server. Try again later.";
  return "Something went wrong. Try again.";
}

function EyeIcon({ crossed }) {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z" />
      <circle cx="12" cy="12" r="3" />
      {crossed && <line x1="3" y1="3" x2="21" y2="21" />}
    </svg>
  );
}

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const role = await login(email, password);
      const home = HOME_BY_ROLE[role];
      if (home) {
        navigate(home, { replace: true });
      } else {
        setError("This account has no access to the application.");
        setSubmitting(false);
      }
    } catch (err) {
      setError(errorMessage(err));
      setSubmitting(false);
    }
  }

  return (
    <div className="centered monitor">
      <svg className="ecg-bg" aria-hidden="true">
        <defs>
          <pattern id="beat" width="240" height="120" patternUnits="userSpaceOnUse">
            <polyline points="0,60 60,60 70,60 78,30 88,95 96,50 104,60 150,60 160,60 168,35 176,85 184,60 240,60" />
          </pattern>
        </defs>
        <rect width="100%" height="120" fill="url(#beat)" />
      </svg>
      <form className="login" onSubmit={handleSubmit}>
        <svg className="trace" viewBox="0 0 240 40" aria-hidden="true">
          <polyline points="0,22 60,22 70,22 78,6 88,36 96,16 104,22 150,22 160,22 168,10 176,32 184,22 240,22" />
        </svg>
        <h1>Sign in to RPM</h1>
        <label htmlFor="email">Email</label>
        <input
          id="email"
          type="email"
          autoComplete="username"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
        <label htmlFor="password">Password</label>
        <div className="password-field">
          <input
            id="password"
            type={showPassword ? "text" : "password"}
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          <button
            type="button"
            className="toggle-password"
            aria-label={showPassword ? "Hide password" : "Show password"}
            aria-pressed={showPassword}
            onClick={() => setShowPassword((v) => !v)}
          >
            <EyeIcon crossed={showPassword} />
          </button>
        </div>
        {error && <p role="alert" className="error">{error}</p>}
        <button type="submit" className="btn" disabled={submitting}>
          {submitting ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </div>
  );
}