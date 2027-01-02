/**
 * COMPONENT (PATIENT SIMULATION)
 * Description: Patient ingestion and simulation management section showing the patient table and operation cards.
 * Responsibility: Connects patient, clinician, and catalog seed state from the usePatients hook to operation cards.
 * Independence: Delegates state management and backend calls to usePatients and renders child cards without direct API calls.
 */

//#region Import

// Hooks
import { usePatients } from "../../hooks/usePatients.js";

// Components
import AssignPatientCard from "./AssignPatientCard.jsx";
import CatalogSeedBar from "./CatalogSeedBar.jsx";
import PatientTable from "./PatientTable.jsx";
import RegisterPatientCard from "./RegisterPatientCard.jsx";

//#endregion

//#region Components

/**
 * Render the patient ingestion and simulation layout with operation cards.
 *
 * @returns {import("react").JSX.Element} The patient simulation management view.
 */
export default function PatientSimulation() {
  const {
    patients = [],
    loading = false,
    loadError = "",
    selectedId = null,
    selected = null,
    handleSelect = () => {},
    reload = () => {},
    assignmentsByPatient = {},
    assignmentsLoadingId = null,
    assignmentsErrorByPatient = {},
    loadPatientAssignments = () => {},
    register,
    assign,
    catalogSeed,
    records,
    clinicians = [],
    isLoadingClinicians = false,
  } = usePatients();

  return (
    <div className="accounts-layout">
      {catalogSeed && (
        <CatalogSeedBar
          progress={catalogSeed.progress}
          isStarting={catalogSeed.isStarting}
          error={catalogSeed.error}
          recordsCount={catalogSeed.recordsCount ?? 0}
          isLoadingRecords={catalogSeed.isLoadingRecords ?? false}
          onStartSeed={catalogSeed.startSeed}
        />
      )}

      <PatientTable
        patients={patients}
        loading={loading}
        loadError={loadError}
        selectedId={selectedId}
        onSelect={handleSelect}
        onRetry={reload}
        assignmentsByPatient={assignmentsByPatient}
        assignmentsLoadingId={assignmentsLoadingId}
        assignmentsErrorByPatient={assignmentsErrorByPatient}
        onToggleAssignments={loadPatientAssignments}
      />

      <div className="ops-grid">
        <RegisterPatientCard
          label={register.label}
          setLabel={register.setLabel}
          dataset={register.dataset}
          setDataset={register.setDataset}
          record={register.record}
          setRecord={register.setRecord}
          registering={register.registering}
          error={register.error}
          created={register.created}
          onSubmit={register.onSubmit}
          records={records}
          isLoadingRecords={catalogSeed?.isLoadingRecords ?? false}
        />

        {assign ? (
          <AssignPatientCard
            selectedPatient={selected}
            clinicianId={assign.clinicianId}
            setClinicianId={assign.setClinicianId}
            assigning={assign.assigning}
            error={assign.error}
            assigned={assign.assigned}
            onSubmit={assign.onSubmit}
            clinicians={clinicians}
            isLoadingClinicians={isLoadingClinicians}
          />
        ) : (
          <section className="card" aria-label="Assign patient">
            <h3>Assign patient</h3>
          </section>
        )}

        <section className="card" aria-label="Replay settings">
          <h3>Replay settings</h3>
        </section>
      </div>
    </div>
  );
}

//#endregion
