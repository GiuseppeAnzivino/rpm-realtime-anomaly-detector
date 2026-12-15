/**
 * COMPONENT (APP LAYOUT)
 * Description: Shared shell for protected areas with a top bar, sidebar index, and active section.
 * Responsibility: Renders navigation links from URL hashes, handles sign-out, and displays the selected section.
 * Independence: Relies on React Router, AuthContext, and parent-supplied section definitions.
 */

//#region Import

// Third party
import { Link, useLocation, useNavigate } from "react-router-dom";

// Application context
import { useAuth } from "../context/AuthContext.jsx";

//#endregion

//#region Components

/**
 * Render the shared layout shell for a protected area and show the active section.
 *
 * @param {object} props - Component props.
 * @param {string} props.title - Area title displayed in the top bar.
 * @param {Array<{ id: string, label: string, content?: import("react").ReactNode }>} props.sections - Available sections for sidebar navigation and content rendering.
 * @returns {import("react").JSX.Element} The rendered layout shell.
 */
export default function AppLayout({ title, sections }) {
  const navigate = useNavigate();
  const { hash } = useLocation();
  const { logout } = useAuth();

  // Default to the first section when the URL hash is missing or does not match any section.
  const active = sections.find((section) => `#${section.id}` === hash) ?? sections[0];

  // Clear the session before redirecting so protected routes do not bounce back.
  async function handleLogout() {
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="shell">
      <header className="topbar">
        <span className="brand">RPM</span>
        <span className="topbar-title">{title}</span>
        <button type="button" className="btn btn-quiet" onClick={handleLogout}>
          Sign out
        </button>
      </header>
      <nav className="sidebar" aria-label="Sections">
        {sections.map((section) => (
          <Link
            key={section.id}
            to={{ hash: `#${section.id}` }}
            aria-current={section.id === active?.id ? "page" : undefined}
          >
            {section.label}
          </Link>
        ))}
      </nav>
      <main className="content">
        {active && (
          <section
            key={active.id}
            id={active.id}
            className={active.content ? "section" : "panel"}
            aria-labelledby={`${active.id}-title`}
          >
            <h2 id={`${active.id}-title`}>{active.label}</h2>
            {active.content}
          </section>
        )}
      </main>
    </div>
  );
}

//#endregion