/**
 * HOOK (USE PATIENTS LIST)
 * Description: Custom React hook managing patient list fetching, selection state, reloads, and assignment cache.
 * Responsibility: Loads registered patients for the authenticated user, tracks selected patient, triggers reloads, and manages cached clinician assignments.
 * Independence: Depends on AuthContext for accessToken, ingestionService for listing, error helpers, and React hooks.
 */

//#region Import

// React
import { useCallback, useEffect, useMemo, useState } from "react";

// Context
import { useAuth } from "../context/AuthContext.jsx";

// Services
import {
  listAssignmentsForPatient,
  listPatients,
} from "../services/ingestionService.js";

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

/**
 * Format an assignment list error into a readable alert message.
 *
 * @param {object | null | undefined} error - Error thrown while listing assignments.
 * @returns {string} User-facing error message.
 */
function listAssignmentsErrorMessage(error) {
  if (error?.status === 403) return "You do not have permission to view assignments.";
  if (error?.status === 0) return "Unable to reach the server.";
  return "Unable to load assigned clinicians.";
}

/**
 * Resolve a readable clinician label from known clinician metadata.
 *
 * @param {object | null | undefined} clinician - Clinician metadata entry.
 * @param {string} fallbackId - Identifier used if no human-readable field is present.
 * @returns {string} Display label for the clinician.
 */
function resolveClinicianLabel(clinician, fallbackId) {
  if (!clinician) return fallbackId;
  const fullName = [clinician.first_name, clinician.last_name]
    .filter(Boolean)
    .join(" ")
    .trim();

  return (
    clinician.full_name ||
    clinician.name ||
    fullName ||
    clinician.email ||
    clinician.username ||
    fallbackId
  );
}

/**
 * Normalize assignment payload items for UI rendering.
 *
 * @param {object | null | undefined} payload - Assignment list response payload.
 * @param {Map<string, object>} clinicianMap - Lookup map keyed by clinician identifier.
 * @returns {Array<object>} Normalized assignment records.
 */
function normalizeAssignments(payload, clinicianMap) {
  const items = Array.isArray(payload?.assignments) ? payload.assignments : [];
  return items.map((item, idx) => {
    const clinicianId = item.clinician_id ?? null;
    const fallbackId = clinicianId ?? `assignment-${idx}`;
    const matched = clinicianId ? clinicianMap.get(clinicianId) : null;

    return {
      id: fallbackId,
      clinicianId,
      patientId: item.patient_id,
      assignedAt: item.assigned_at ?? null,
      label:
        item.clinician_name ||
        (matched ? resolveClinicianLabel(matched, fallbackId) : fallbackId),
    };
  });
}

//#endregion

//#region Hooks

/**
 * Manage registered patient list state, selection, reload lifecycle, and assignment cache.
 *
 * @param {object} [options] - Hook options.
 * @param {Array<object>} [options.clinicians=[]] - Known clinicians used to resolve names.
 * @returns {object} Auth token, patients list, loading/error states, selection state, assignment helpers, and reload callback.
 */
export function usePatientsList({ clinicians = [] } = {}) {
  const { accessToken } = useAuth();
  const [patients, setPatients] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [selectedId, setSelectedId] = useState(null);

  const [rawAssignmentsByPatient, setRawAssignmentsByPatient] = useState({});
  const [assignmentsLoadingId, setAssignmentsLoadingId] = useState(null);
  const [assignmentsErrorByPatient, setAssignmentsErrorByPatient] = useState({});

  const clinicianMap = useMemo(() => {
    const map = new Map();
    for (const clinician of clinicians ?? []) {
      const id =
        clinician?.id ?? clinician?.clinician_id ?? clinician?.user_id ?? null;
      if (id) map.set(id, clinician);
    }
    return map;
  }, [clinicians]);

  const assignmentsByPatient = useMemo(() => {
    const resolved = {};
    for (const [patientId, payload] of Object.entries(rawAssignmentsByPatient)) {
      resolved[patientId] = normalizeAssignments(payload, clinicianMap);
    }
    return resolved;
  }, [rawAssignmentsByPatient, clinicianMap]);

  const selected = patients.find((patient) => patient.patient_id === selectedId);

    useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setLoadError("");

    (async () => {
      try {
        const data = await listPatients(accessToken);
        if (cancelled) return;

        const nextPatients = Array.isArray(data) ? data : [];
        setPatients(nextPatients);
        setLoading(false);

        if (!accessToken || nextPatients.length === 0) return;

        const results = await Promise.allSettled(
          nextPatients.map(async (patient) => {
            const payload = await listAssignmentsForPatient(
              accessToken,
              patient.patient_id
            );
            return { patientId: patient.patient_id, payload };
          })
        );

        if (cancelled) return;
        setRawAssignmentsByPatient((prev) => {
          const next = { ...prev };
          for (const result of results) {
            if (result.status === "fulfilled") {
              next[result.value.patientId] = result.value.payload;
            }
          }
          return next;
        });
      } catch (error) {
        if (cancelled) return;
        setLoadError(listPatientsErrorMessage(error));
        setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [accessToken, reloadKey]);

  /**
   * Load assignments for a patient, using cache unless forced.
   *
   * @param {string} patientId - Target patient identifier.
   * @param {object} [options] - Fetch options.
   * @param {boolean} [options.force=false] - Force a fresh network request.
   * @returns {Promise<void>}
   */
  const loadPatientAssignments = useCallback(
    async (patientId, { force = false } = {}) => {
      if (!patientId || !accessToken) return;
      const alreadyCached = Object.prototype.hasOwnProperty.call(
        rawAssignmentsByPatient,
        patientId
      );
      if (!force && alreadyCached) return;

      setAssignmentsLoadingId(patientId);
      setAssignmentsErrorByPatient((prev) => ({ ...prev, [patientId]: "" }));

      try {
        const data = await listAssignmentsForPatient(accessToken, patientId);
        setRawAssignmentsByPatient((prev) => ({ ...prev, [patientId]: data }));
      } catch (error) {
        setAssignmentsErrorByPatient((prev) => ({
          ...prev,
          [patientId]: listAssignmentsErrorMessage(error),
        }));
      } finally {
        setAssignmentsLoadingId((current) =>
          current === patientId ? null : current
        );
      }
    },
    [accessToken, rawAssignmentsByPatient]
  );

  /**
   * Force-refresh cached assignments for a single patient.
   *
   * @param {string} patientId - Target patient identifier.
   * @returns {Promise<void>}
   */
  const refreshPatientAssignments = useCallback(
    (patientId) => loadPatientAssignments(patientId, { force: true }),
    [loadPatientAssignments]
  );

  /**
   * Reset loading/error states, clear assignment cache, and trigger a reload.
   */
  function reload() {
    setLoading(true);
    setLoadError("");
    setRawAssignmentsByPatient({});
    setAssignmentsLoadingId(null);
    setAssignmentsErrorByPatient({});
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
    assignmentsByPatient,
    assignmentsLoadingId,
    assignmentsErrorByPatient,
    loadPatientAssignments,
    refreshPatientAssignments,
  };
}

//#endregion
