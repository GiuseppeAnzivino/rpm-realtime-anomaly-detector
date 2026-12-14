import AppLayout from "../components/AppLayout.jsx";
import ClinicianAccounts from "../components/clinicians/ClinicianAccounts.jsx";

const SECTIONS = [
  { id: "clinicians", label: "Clinician Management", content: <ClinicianAccounts /> },
  { id: "ingestion", label: "Ingestion Management" },
  { id: "analytics", label: "Analytic Overview" },
];

export default function AdminPage() {
  return <AppLayout title="Administrator Area" sections={SECTIONS} />;
}