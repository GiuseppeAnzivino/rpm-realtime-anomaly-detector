/**
 * HOOK (USE PATIENT CREATE)
 * Description: Custom React hook managing form state, validation, and submission for registering a patient for ingestion.
 * Responsibility: Handles patient identifier, dataset, and record inputs, resolves default signals for the selected record, calls createPatient, triggers list reload, and exposes creation feedback.
 * Independence: Depends on ingestionService for creation, errorMessage utilities for status mapping, and React state hooks.
 */

//#region Import

// React
import { useState } from "react";

// Services
import { createPatient } from "../services/ingestionService.js";

// Utilities
import { createErrorMessage } from "../utils/patients/errorMessage.js";

//#endregion

//#region Constants

// Default signals per record identifier until a dynamic catalog/signal picker is wired.
const DEFAULT_SIGNALS_BY_RECORD = {
  "mitdb/100": ["MLII", "V5"],
  "mitdb/101": ["MLII", "V1"],
  "bidmc/bidmc01": ["II", "PLETH"],
};

//#endregion

//#region Hooks

/**
 * Manage state and submission logic for creating a new patient in IDLE state.
 *
 * @param {object} params - Hook configuration parameters.
 * @param {string} [params.accessToken] - Bearer access token for authenticated requests.
 * @param {Function} [params.reload] - Optional callback invoked to refresh the patient list after creation.
 * @returns {object} Controlled form state, submission status, error/created feedback, and submit handler.
 */
export function usePatientCreate({ accessToken, reload = () => {} } = {}) {
  const [label, setLabel] = useState("");
  const [dataset, setDataset] = useState("");
  const [record, setRecord] = useState("");
  const [registering, setRegistering] = useState(false);
  const [createError, setCreateError] = useState("");
  const [created, setCreated] = useState(null);

  async function handleCreate(event) {
    event.preventDefault();
    setCreateError("");
    setCreated(null);

    const trimmedLabel = label.trim();
    if (!trimmedLabel || !record) {
      setCreateError(
        "Check the patient identifier, dataset, record, and selected signals, then try again."
      );
      return;
    }

    const signals = DEFAULT_SIGNALS_BY_RECORD[record] ?? [];

    setRegistering(true);
    try {
      const result = await createPatient(accessToken, {
        record,
        signals,
        label: trimmedLabel,
      });
      setCreated(result ?? { label: trimmedLabel, record, signals, state: "IDLE" });
      setLabel("");
      setDataset("");
      setRecord("");
      reload();
    } catch (error) {
      setCreateError(createErrorMessage(error));
    } finally {
      setRegistering(false);
    }
  }

  return {
    label,
    setLabel,
    dataset,
    setDataset,
    record,
    setRecord,
    registering,
    error: createError,
    created,
    onSubmit: handleCreate,
  };
}

//#endregion