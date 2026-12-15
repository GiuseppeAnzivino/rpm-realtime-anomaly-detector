/**
 * PAGE (NOT FOUND PAGE)
 * Description: Fallback page shown when no route matches the requested URL.
 * Responsibility: Displays a not-found heading and a link back to the home route.
 * Independence: Pure presentational component relying only on React Router's Link component.
 */

//#region Import

// Third party
import { Link } from "react-router-dom";

//#endregion

//#region Components

/**
 * Render the fallback not-found page with a link back to the home route.
 *
 * @returns {import("react").JSX.Element} The rendered not-found page.
 */
export default function NotFoundPage() {
  return (
    <div className="centered">
      <h1>Page not found</h1>
      <p><Link to="/">Back to home</Link></p>
    </div>
  );
}

//#endregion