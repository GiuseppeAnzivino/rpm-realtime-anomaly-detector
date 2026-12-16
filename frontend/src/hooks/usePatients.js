/**
 * HOOK (USE PATIENTS)
 * Description: Composite React hook coordinating patient state, catalog records, and ingestion operation workflows.
 * Responsibility: Composes patient creation, catalog record listing, and catalog seeding sub-hooks and exposes state and handlers to components.
 * Independence: Delegates domain requests and error mapping to sub-hooks and ingestionService without direct DOM logic.
 */

//#region Import

import { useCallback, useEffect, useState } from "react";

// Context
import { useAuth } from "../context/AuthContext.jsx";

// Hooks
import { useCatalogSeed } from "./useCatalogSeed.js";
import { usePatientCreate } from "./usePatientCreate.js";

// Services
import { listRecords } from "../services/ingestionService.js";

//#endregion

//#region Hooks

/**
 * Coordinate patient ingestion state, catalog records, and sub-hook controllers.
 *
 * @returns {object} Patient state, catalog records, selection placeholders, and sub-hook controllers (`register`, `catalogSeed`).
 */
export function usePatients() {
  const { accessToken } = useAuth();
  const register = usePatientCreate({ accessToken });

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

  return {
    patients: [],
    loading: false,
    loadError: null,
    selectedId: null,
    selected: null,
    records,
    reload: () => {},
    handleSelect: () => {},
    register,
    catalogSeed,
  };
}

//#endregion