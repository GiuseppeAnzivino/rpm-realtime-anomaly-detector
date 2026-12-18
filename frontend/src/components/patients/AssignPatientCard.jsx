/**
 * COMPONENT (ASSIGN PATIENT CARD)
 * Description: Card form for assigning an active clinician to the selected patient and displaying assignment status.
 * Responsibility: Shows the selected patient context, filters active clinicians into a dropdown, submits assignment, and renders feedback.
 * Independence: Relies on parent-supplied assignment state, clinician list, and handlers without direct API calls.
 */

//#region Import

//#endregion

//#region Helpers

function getClinicianId(clinician) {
  return clinician?.clinician_id ?? clinician?.user_id ?? clinician?.id ?? "";
}

function getClinicianLabel(clinician) {
  const id = getClinicianId(clinician);
  const name =
    clinician?.full_name ??
    clinician?.name ??
    clinician?.email ??
    clinician?.username ??
    "";

  if (name && id) return `${name} (${id})`;
  return name || id;
}

function isActiveClinician(clinician) {
  if (!clinician) return false;
  if (clinician.revoked_at) return false;
  if (clinician.is_active === false) return false;
  if (typeof clinician.status === "string") {
    const normalized = clinician.status.toLowerCase();
    if (normalized === "revoked" || normalized === "inactive" || normalized === "disabled") {
      return false;
    }
  }
  return true;
}

//#endregion

//#region Components

/**
 * Render the card form used to assign an active clinician to a selected patient.
 *
 * @param {object} props - Component props.
 * @param {object | null | undefined} props.selectedPatient - Currently selected patient record.
 * @param {string} props.clinicianId - Selected clinician identifier value.
 * @param {(value: string) => void} props.setClinicianId - Setter for the selected clinician identifier.
 * @param {boolean} props.assigning - Whether an assignment request is currently in progress.
 * @param {string | null | undefined} props.error - Error message shown when assignment fails.
 * @param {object | null | undefined} props.assigned - Newly created assignment payload.
 * @param {(event: import("react").FormEvent<HTMLFormElement>) => void} props.onSubmit - Form submit handler for assigning a clinician.
 * @param {Array<object>} [props.clinicians] - Clinicians list to filter for active accounts.
 * @param {boolean} [props.isLoadingClinicians] - Whether available clinicians are currently loading.
 * @returns {import("react").JSX.Element} The rendered assign patient card.
 */
export default function AssignPatientCard({
  selectedPatient,
  clinicianId,
  setClinicianId,
  assigning,
  error,
  assigned,
  onSubmit,
  clinicians = [],
  isLoadingClinicians = false,
}) {
  const activeClinicians = clinicians.filter(
    (clinician) => isActiveClinician(clinician) && Boolean(getClinicianId(clinician))
  );
  const patientLabel =
    selectedPatient?.label ?? selectedPatient?.patient_id ?? null;
  const isDisabled =
    assigning ||
    !selectedPatient ||
    isLoadingClinicians ||
    activeClinicians.length === 0;

  return (
    <section className="card op-card" aria-labelledby="op-assign-patient-title">
      <h3 id="op-assign-patient-title">Assign patient</h3>
      <p className="hint">
        {patientLabel
          ? `Selected patient: ${patientLabel}`
          : "Select a patient from the table first."}
      </p>
      <form className="op-form" onSubmit={onSubmit}>
        <label>
          Clinician
          <select
            name="clinicianId"
            value={clinicianId}
            onChange={(event) => setClinicianId(event.target.value)}
            disabled={isDisabled}
            required
          >
            <option value="">
              {isLoadingClinicians
                ? "Loading clinicians..."
                : activeClinicians.length === 0
                  ? "No active clinicians available"
                  : "Select clinician"}
            </option>
            {activeClinicians.map((clinician, index) => {
              const id = getClinicianId(clinician);
              return (
                <option key={id || index} value={id}>
                  {getClinicianLabel(clinician)}
                </option>
              );
            })}
          </select>
        </label>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        {assigned && (
          <p role="status" className="hint">
            Assigned clinician <code>{assigned.clinician_id ?? clinicianId}</code>{" "}
            to patient <code>{patientLabel ?? assigned.patient_id}</code>.
          </p>
        )}
        <button
          type="submit"
          className="btn btn-create"
          disabled={isDisabled || !clinicianId}
        >
          {assigning ? "Assigning..." : "Assign"}
        </button>
      </form>
    </section>
  );
}

//#endregion