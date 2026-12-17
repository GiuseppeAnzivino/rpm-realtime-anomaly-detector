/**
 * COMPONENT (PATIENT SIMULATION)
 * Description: Patient ingestion and simulation management section showing the patient table and operation cards.
 * Responsibility: Connects patient and catalog seed state from the usePatients hook to operation cards.
 * Independence: Delegates state management and backend calls to usePatients and renders child cards without direct API calls.
 */

//#region Import

// Hooks
import { usePatients } from "../../hooks/usePatients.js";

// Components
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
    handleSelect = () => {},
    reload = () => {},
    register,
    catalogSeed,
    records,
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

        <section className="card" aria-label="Assign patient">
          <h3>Assign patient</h3>
        </section>

        <section className="card" aria-label="Replay settings">
          <h3>Replay settings</h3>
        </section>
      </div>
    </div>
  );
}

//#endregion