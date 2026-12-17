/**
 * HOOK (USE PATIENTS)
 * Description: Composite React hook coordinating patient state, catalog records, and ingestion operation workflows.
 * Responsibility: Composes patient listing, creation, catalog record listing, and catalog seeding sub-hooks and exposes state and handlers to components.
 * Independence: Delegates domain requests and error mapping to sub-hooks and ingestionService without direct DOM logic.
 */

//#region Import

import { useCallback, useEffect, useState } from "react";

// Context
import { useAuth } from "../context/AuthContext.jsx";

// Hooks
import { useCatalogSeed } from "./useCatalogSeed.js";
import { usePatientCreate } from "./usePatientCreate.js";
import { usePatientsList } from "./usePatientList.js";

// Services
import { listRecords } from "../services/ingestionService.js";

//#endregion

//#region Hooks

/**
 * Coordinate patient ingestion state, catalog records, and sub-hook controllers.
 *
 * @returns {object} Patient list/selection state, catalog records, and sub-hook controllers (`register`, `catalogSeed`).
 */
export function usePatients() {
  const { accessToken } = useAuth();
  const register = usePatientCreate({ accessToken });
  const {
    patients,
    loading,
    loadError,
    selectedId,
    setSelectedId,
    selected,
    reload,
  } = usePatientsList();

  const [records, setRecords] = useState([]);
  const [isLoadingRecords, setIsLoadingRecords] = useState(false);

  const reloadRecords = useCallback(async () => {
    if (!accessToken) {
      setRecords([]);
      return [];
    }

    setIsLoadingRecords(true);
    try {
      const items = await listRecords(accessToken);
      const nextRecords = Array.isArray(items) ? items : [];
      setRecords(nextRecords);
      return nextRecords;
    } catch {
      return [];
    } finally {
      setIsLoadingRecords(false);
    }
  }, [accessToken]);

  useEffect(() => {
    void reloadRecords();
  }, [reloadRecords]);

  const seed = useCatalogSeed({
    accessToken,
    onCompleted: reloadRecords,
  });

  const catalogSeed = {
    ...seed,
    recordsCount: records.length,
    isLoadingRecords,
    reloadRecords,
  };

  function handleSelect(patientOrId) {
    const nextId =
      typeof patientOrId === "string"
        ? patientOrId
        : patientOrId?.patient_id ?? null;
    setSelectedId(nextId);
  }

  return {
    patients,
    loading,
    loadError,
    selectedId,
    selected,
    records,
    reload,
    handleSelect,
    register,
    catalogSeed,
  };
}

//#endregion