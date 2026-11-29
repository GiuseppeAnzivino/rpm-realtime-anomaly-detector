import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

/**
 * Struttura comune delle aree protette: barra superiore con logout, indice delle sezioni
 * a sinistra e, a destra, solo la sezione selezionata.
 *
 * `sections` è un elenco di { id, label, content? }. La sezione attiva è quella indicata
 * dall'hash dell'URL (#id); se l'hash manca o non corrisponde a nessuna voce, è la prima.
 * Una sezione senza `content` è mostrata come un unico pannello; una con `content` mostra
 * il titolo e lascia al contenuto la composizione delle proprie schede.
 */
export default function AppLayout({ title, sections }) {
  const navigate = useNavigate();
  const { hash } = useLocation();
  const { logout } = useAuth();

  const active = sections.find((section) => `#${section.id}` === hash) ?? sections[0];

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