/**
 * HOOK (USE CLINICIANS LIST)
 * Description: Custom React hook managing clinician list fetching, selection state, action permissions, and reloads.
 * Responsibility: Loads clinician records for the authenticated user, tracks selected clinician and edit/delete eligibility, and triggers reloads.
 * Independence: Depends on AuthContext for accessToken, authService for listing, errorMessage utilities for status mapping, and React hooks.
 */

//#region Import

// React
import { useEffect, useState } from "react";

// Context
import { useAuth } from "../context/AuthContext.jsx";

// Services
import { listClinicians } from "../services/authService.js";

// Utilities
import { listErrorMessage } from "../utils/clinicians/errorMessage.js";

//#endregion

//#region Hooks

/**
 * Manage clinician account list state, selection, permissions, and reload lifecycle.
 *
 * @returns {object} Auth token, list data, loading/error states, selection state and derived permissions, and reload callback.
 */
export function useCliniciansList() {
  const { accessToken } = useAuth();
  const [clinicians, setClinicians] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [selectedId, setSelectedId] = useState(null);

  const selected = clinicians.find((clinician) => clinician.user_id === selectedId);
  const canEdit = Boolean(selected) && !selected.revoked_at;
  const canDelete = Boolean(selected) && Boolean(selected.revoked_at);

  useEffect(() => {
    let cancelled = false;
    listClinicians(accessToken)
      .then((data) => {
        if (cancelled) return;
        setClinicians(data);
        setLoading(false);
      })
      .catch((error) => {
        if (cancelled) return;
        setLoadError(listErrorMessage(error));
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
    clinicians,
    loading,
    loadError,
    selectedId,
    setSelectedId,
    selected,
    canEdit,
    canDelete,
    reload,
  };
}

//#endregion