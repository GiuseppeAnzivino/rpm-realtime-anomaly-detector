/**
 * PAGE (ADMIN PAGE)
 * Description: Administrator area page defining available sections and rendering the shared layout.
 * Responsibility: Configures navigation sections for clinician management, ingestion, and analytics inside AppLayout.
 * Independence: Composes AppLayout and ClinicianAccounts without handling auth or backend logic directly.
 */

//#region Import

// Components
import AppLayout from "../components/AppLayout.jsx";
import ClinicianAccounts from "../components/clinicians/ClinicianAccounts.jsx";
import PatientSimulation from "../components/patients/PatientSimulation.jsx"

//#endregion

//#region Constants

// Top-level sections exposed in the administrator navigation layout.
const SECTIONS = [
  { id: "clinicians", label: "Clinician Management", content: <ClinicianAccounts /> },
  { id: "ingestion", label: "Ingestion Management", content: <PatientSimulation/>},
  { id: "analytics", label: "Analytic Overview" },
];

//#endregion

//#region Components

/**
 * Render the administrator area page inside the shared layout shell.
 *
 * @returns {import("react").JSX.Element} The rendered administrator page.
 */
export default function AdminPage() {
  return <AppLayout title="Administrator Area" sections={SECTIONS} />;
}

//#endregion