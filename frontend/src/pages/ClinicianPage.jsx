/**
 * PAGE (CLINICIAN PAGE)
 * Description: Clinician area page defining available sections and rendering the shared layout.
 * Responsibility: Configures navigation sections for real-time anomalies and history inside AppLayout.
 * Independence: Composes AppLayout without handling auth or backend logic directly.
 */

//#region Import

// Components
import AppLayout from "../components/AppLayout.jsx";

//#endregion

//#region Constants

// Top-level sections exposed in the clinician navigation layout.
const SECTIONS = [
  { id: "anomalies", label: "Real-time anomalies" },
  { id: "history", label: "History" },
]

//#endregion

//#region Components

/**
 * Render the clinician area page inside the shared layout shell.
 *
 * @returns {import("react").JSX.Element} The rendered clinician page.
 */
export default function ClinicianPage() {
  return <AppLayout title="Clinician Area" sections={SECTIONS} />;
}

//#endregion