/**
 * HOOK (USE PATIENT ASSIGN)
 * Description: Custom React hook managing form state, validation, and submission for assigning a clinician to a patient.
 * Responsibility: Handles clinician selection against the active patient, calls assignClinicianToPatient, triggers reload callbacks, and exposes assignment feedback.
 * Independence: Depends on ingestionService for assignment requests, errorMessage utilities for status mapping, and React state hooks.
 */

//#region Import

// React
import { useState } from "react";

// Services
import { assignClinicianToPatient } from "../services/ingestionService.js";

// Utilities
import { createErrorMessage } from "../utils/patients/errorMessage.js";

//#endregion

//#region Hooks

/**
 * Manage state and submission logic for assigning a clinician to a patient.
 *
 * @param {object} params - Hook configuration parameters.
 * @param {string} [params.accessToken] - Bearer access token for authenticated requests.
 * @param {string | null} [params.patientId] - Selected patient identifier.
 * @param {Function} [params.onCompleted] - Optional callback invoked after a successful assignment.
 * @returns {object} Controlled clinician selection, submission status, error/assigned feedback, and submit handler.
 */
export function usePatientAssign({
  accessToken,
  patientId = null,
  onCompleted = () => {},
} = {}) {
  const [clinicianId, setClinicianId] = useState("");
  const [assigning, setAssigning] = useState(false);
  const [assignError, setAssignError] = useState("");
  const [assigned, setAssigned] = useState(null);

  async function handleAssign(event) {
    event.preventDefault();
    setAssignError("");
    setAssigned(null);

    const trimmedClinicianId = clinicianId.trim();
    if (!patientId || !trimmedClinicianId) {
      setAssignError("Select a patient and a clinician, then try again.");
      return;
    }

    setAssigning(true);
    try {
      const result = await assignClinicianToPatient(
        accessToken,
        patientId,
        trimmedClinicianId
      );
      setAssigned(
        result ?? {
          patient_id: patientId,
          clinician_id: trimmedClinicianId,
        }
      );
      setClinicianId("");
      onCompleted();
    } catch (error) {
      setAssignError(createErrorMessage(error));
    } finally {
      setAssigning(false);
    }
  }

  return {
    clinicianId,
    setClinicianId,
    assigning,
    error: assignError,
    assigned,
    onSubmit: handleAssign,
  };
}

//#endregion