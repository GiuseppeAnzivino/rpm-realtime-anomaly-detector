/**
 * HOOK (USE PATIENTS LIST)
 * Description: Custom React hook managing patient list fetching, selection state, and reloads.
 * Responsibility: Loads registered patients for the authenticated user, tracks selected patient, and triggers reloads.
 * Independence: Depends on AuthContext for accessToken, ingestionService for listing, error helpers, and React hooks.
 */

//#region Import

// React
import { useEffect, useState } from "react";

// Context
import { useAuth } from "../context/AuthContext.jsx";

// Services
import { listPatients } from "../services/ingestionService.js";

//#endregion

//#region Helpers

/**
 * Format a patient list error into a readable alert message.
 *
 * @param {object | null | undefined} error - Error thrown while listing patients.
 * @returns {string} User-facing error message.
 */
function listPatientsErrorMessage(error) {
  if (error?.status === 401) return "Your session has expired. Please sign in again.";
  if (error?.status === 403) return "You do not have permission to view patients.";
  if (error?.status === 0) return "Unable to reach the server. Please try again later.";
  return "Unable to load patients.";
}

//#endregion

//#region Hooks

/**
 * Manage registered patient list state, selection, and reload lifecycle.
 *
 * @returns {object} Auth token, patients list, loading/error states, selection state, and reload callback.
 */
export function usePatientsList() {
  const { accessToken } = useAuth();
  const [patients, setPatients] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [selectedId, setSelectedId] = useState(null);

  const selected = patients.find((patient) => patient.patient_id === selectedId);

  useEffect(() => {
    let cancelled = false;
    listPatients(accessToken)
      .then((data) => {
        if (cancelled) return;
        setPatients(Array.isArray(data) ? data : []);
        setLoading(false);
      })
      .catch((error) => {
        if (cancelled) return;
        setLoadError(listPatientsErrorMessage(error));
        setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [accessToken, reloadKey]);

  function reload() {
    setLoading(true);
    setLoadError("");
    setReloadKey((key) => key + 1);
  }

  return {
    accessToken,
    patients,
    loading,
    loadError,
    selectedId,
    setSelectedId,
    selected,
    reload,
  };
}

//#endregion