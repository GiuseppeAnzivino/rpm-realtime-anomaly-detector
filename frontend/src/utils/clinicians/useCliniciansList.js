import { useEffect, useState } from "react";

import { useAuth } from "../../context/AuthContext.jsx";
import { listClinicians } from "../../services/authService.js";
import { listErrorMessage } from "./errorMessage.js";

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